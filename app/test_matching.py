"""Pure engine and storage regression tests; no Django dependency."""
import random
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from .matching import BUY, SELL, SAT, USD, ExchangeError, order_units, plan
from .store import Store, START_BTC, START_USD

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db=Store(Path(self.tmp.name)/'trading.sqlite3')
        for owner in ('alice','bob','carol'):
            self.db.ensure_wallet(owner)
        self.initial=(3*START_BTC,3*START_USD)
        self.seq=0
    def place(self,owner,side,p,q):
        self.seq+=1
        return self.db.place(owner,side,p,q,str(self.seq))
    def snap(self,owner):
        return self.db.snapshot(owner)
    def tearDown(self):
        self.assertEqual(self.db.totals(),self.initial)
        for owner in ('alice','bob','carol'):
            w=self.snap(owner)['wallet']
            self.assertGreaterEqual(w['btc'],0)
            self.assertGreaterEqual(w['usd'],0)
    def test_limit_no_cross(self):
        self.place('alice',SELL,'200','1')
        self.place('bob',BUY,'100','1')
        self.assertEqual(self.snap('bob')['trades'],[])
        self.assertEqual(self.snap('bob')['locked_usd'],100*USD)
        self.assertEqual(self.snap('alice')['locked_btc'],SAT)
    def test_exact_and_maker_price(self):
        self.place('alice',SELL,'40000','1')
        self.place('bob',BUY,'50000','1')
        a,b=self.snap('alice'),self.snap('bob')
        self.assertEqual(a['wallet']['usd'],START_USD+40000*USD)
        self.assertEqual(b['wallet']['usd'],START_USD-40000*USD)
        self.assertEqual(b['wallet']['btc'],START_BTC+SAT)
        self.assertEqual(b['locked_usd'],0)
        self.assertEqual(b['trades'][0]['price'],4000000)
    def test_price_priority_and_multiple_makers(self):
        expensive=self.place('alice',SELL,'120','1')
        cheap=self.place('carol',SELL,'100','1')
        self.place('bob',BUY,'130','1.5')
        trades=self.snap('bob')['trades']
        self.assertEqual([x['maker'] for x in reversed(trades)],[cheap,expensive])
        self.assertEqual(self.snap('alice')['wallet']['usd'],START_USD+60*USD)
        self.assertEqual(self.snap('carol')['wallet']['usd'],START_USD+100*USD)
    def test_time_priority(self):
        first=self.place('carol',SELL,'100','1')
        self.place('alice',SELL,'100','1')
        self.place('bob',BUY,'100','1')
        self.assertEqual(self.snap('bob')['trades'][0]['maker'],first)
    def test_sell_highest_bid(self):
        self.place('alice',BUY,'100','1')
        best=self.place('bob',BUY,'120','1')
        self.place('carol',SELL,'90','1')
        self.assertEqual(self.snap('carol')['trades'][0]['maker'],best)
    def test_partial_fill_and_cancel(self):
        self.place('alice',SELL,'100','0.5')
        oid=self.place('bob',BUY,'120','1')
        b=self.snap('bob')
        self.assertEqual(b['locked_usd'],60*USD)
        self.assertEqual(b['wallet']['usd'],START_USD-110*USD)
        self.db.cancel('bob',oid)
        self.assertEqual(self.snap('bob')['wallet']['usd'],START_USD-50*USD)
    def test_cancel_sell_refund(self):
        oid=self.place('alice',SELL,'100','1')
        self.db.cancel('alice',oid)
        self.assertEqual(self.snap('alice')['wallet']['btc'],START_BTC)
        self.assertEqual(self.snap('alice')['orders'][0]['status'],'cancelled')
    def test_foreign_cancel(self):
        oid=self.place('alice',SELL,'100','1')
        with self.assertRaises(ExchangeError): self.db.cancel('bob',oid)
        self.assertEqual(self.snap('alice')['locked_btc'],SAT)
    def test_double_cancel(self):
        oid=self.place('alice',SELL,'100','1')
        self.db.cancel('alice',oid)
        with self.assertRaises(ExchangeError): self.db.cancel('alice',oid)
    def test_insufficient_btc(self):
        self.place('alice',SELL,'100','2')
        with self.assertRaises(ExchangeError): self.place('alice',SELL,'100','0.1')
        self.assertEqual(len(self.snap('alice')['orders']),1)
    def test_insufficient_usd(self):
        self.place('alice',BUY,'100000','1')
        with self.assertRaises(ExchangeError): self.place('alice',BUY,'100','1')
    def test_self_cross_rollback(self):
        self.place('alice',SELL,'100','1')
        before=self.snap('alice')
        with self.assertRaises(ExchangeError): self.place('alice',BUY,'110','1')
        self.assertEqual(before,self.snap('alice'))
    def test_replay(self):
        a=self.db.place('alice',BUY,'100','1','same')
        b=self.db.place('alice',BUY,'100.00','1.0','same')
        self.assertEqual(a,b)
        self.assertEqual(len(self.snap('alice')['orders']),1)
        with self.assertRaises(ExchangeError): self.db.place('alice',BUY,'101','1','same')
    def test_rollback_after_fill_failure(self):
        self.place('alice',SELL,'100','1')
        before=self.snap('alice'),self.snap('bob')
        with patch.object(Store,'update_remaining',side_effect=RuntimeError('test interruption')):
            with self.assertRaises(RuntimeError): self.place('bob',BUY,'120','1')
        self.assertEqual(before,(self.snap('alice'),self.snap('bob')))
    def test_concurrent_reservations(self):
        def submit(i):
            try:
                self.db.place('alice',SELL,'100','2',str(i))
                return True
            except ExchangeError:
                return False
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(submit,range(8))),1)
    def test_smallest_units(self):
        self.place('alice',SELL,'0.01','0.00000001')
        self.place('bob',BUY,'0.02','0.00000001')
        self.assertEqual(self.snap('alice')['wallet']['usd'],START_USD+1)
        self.assertEqual(self.snap('bob')['wallet']['usd'],START_USD-1)
    def test_wallet_seed_once_and_reopen(self):
        self.place('alice',SELL,'100','1')
        other=Store(self.db.path)
        other.ensure_wallet('alice')
        self.assertEqual(other.snapshot('alice'),self.snap('alice'))
    def test_randomized_conservation(self):
        rng=random.Random(137)
        for _ in range(250):
            user=rng.choice(['alice','bob','carol'])
            try:
                if rng.randrange(4)==0:
                    active=[o for o in self.snap(user)['orders'] if o['status']=='open']
                    if active: self.db.cancel(user,rng.choice(active)['id'])
                else:
                    self.place(user,rng.choice([BUY,SELL]),str(rng.randrange(90,110)),rng.choice(['0.01','0.1','0.25','1']))
            except ExchangeError: pass
            self.assertEqual(self.db.totals(),self.initial)
    def test_invalid_inputs(self):
        for price,qty in [('0','1'),('-2','1'),('NaN','1'),('1','Infinity'),('1.001','1'),('1','0.000000001'),('1','0'),('1','-1'),('1000001','1'),('1','11'),('1e100000','1')]:
            with self.subTest(price=price,qty=qty),self.assertRaises(ExchangeError): self.place('alice',BUY,price,qty)
        self.assertEqual(self.snap('alice')['orders'],[])
    def test_open_orders_not_negative_after_partial(self):
        self.place('alice',SELL,'100','2')
        self.place('bob',BUY,'100','1')
        self.place('carol',BUY,'100','1')
        self.assertEqual(self.snap('alice')['locked_btc'],0)
        self.assertEqual(len(self.snap('alice')['trades']),2)
        self.assertEqual(self.snap('alice')['orders'][0]['status'],'filled')
    def test_plan_pure(self):
        b=[{'id':2,'owner':'bob','price':100,'remaining':3},{'id':1,'owner':'carol','price':100,'remaining':3}]
        self.assertEqual([(o['id'],q) for o,q in plan(BUY,'alice',100,4,b)],[(1,3),(2,1)])
        self.assertEqual(b[0]['remaining'],3)

if __name__=='__main__': unittest.main()
