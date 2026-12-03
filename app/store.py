"""SQLite trading ledger, independent of Django. Every write is serialized and atomic."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from .matching import BUY, SELL, SAT, USD, ExchangeError, order_units, plan

START_BTC = 2 * SAT
START_USD = 100_000 * USD
SCHEMA = '''
CREATE TABLE IF NOT EXISTS wallets (
 owner TEXT PRIMARY KEY, btc INTEGER NOT NULL CHECK(btc>=0), usd INTEGER NOT NULL CHECK(usd>=0));
CREATE TABLE IF NOT EXISTS orders (
 id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT NOT NULL REFERENCES wallets(owner),
 side TEXT NOT NULL CHECK(side IN ('buy','sell')), price INTEGER NOT NULL CHECK(price BETWEEN 1 AND 100000000),
 quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 1000000000),
 remaining INTEGER NOT NULL CHECK(remaining>=0 AND remaining<=quantity),
 status TEXT NOT NULL CHECK(status IN ('open','filled','cancelled')),
 client_id TEXT NOT NULL, created TEXT NOT NULL, UNIQUE(owner,client_id),
 CHECK((status='filled' AND remaining=0) OR (status IN ('open','cancelled') AND remaining>0)));
CREATE INDEX IF NOT EXISTS book_idx ON orders(status,side,price,id);
CREATE TABLE IF NOT EXISTS trades (
 id INTEGER PRIMARY KEY AUTOINCREMENT, maker INTEGER NOT NULL REFERENCES orders(id),
 taker INTEGER NOT NULL REFERENCES orders(id), buyer TEXT NOT NULL REFERENCES wallets(owner),
 seller TEXT NOT NULL REFERENCES wallets(owner), price INTEGER NOT NULL CHECK(price>0),
 quantity INTEGER NOT NULL CHECK(quantity>0), created TEXT NOT NULL, CHECK(buyer<>seller));
'''

def now():
    return datetime.now(timezone.utc).isoformat()

class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        c.row_factory = sqlite3.Row
        try:
            c.execute('PRAGMA foreign_keys=ON')
            yield c
        finally:
            c.close()

    @contextmanager
    def write(self):
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            try:
                yield c
                c.commit()
            except BaseException:
                c.rollback()
                raise

    def ensure_wallet(self, owner):
        if not isinstance(owner, str) or not 1 <= len(owner) <= 128:
            raise ExchangeError('Invalid owner.')
        with self.write() as c:
            c.execute('INSERT OR IGNORE INTO wallets VALUES (?,?,?)', (owner, START_BTC, START_USD))

    @staticmethod
    def change(c, owner, btc=0, usd=0):
        # Compute in Python to avoid SQLite silently promoting overflow to REAL.
        w = c.execute('SELECT * FROM wallets WHERE owner=?', (owner,)).fetchone()
        if w is None:
            raise ExchangeError('Wallet not found.')
        b, u = w['btc'] + btc, w['usd'] + usd
        if min(b,u) < 0:
            raise ExchangeError('Insufficient available funds.')
        if max(b,u) > 2**63-1:
            raise ExchangeError('Simulation balance limit exceeded.')
        c.execute('UPDATE wallets SET btc=?,usd=? WHERE owner=?', (b,u,owner))

    @staticmethod
    def update_remaining(c, order_id, remaining):
        c.execute('UPDATE orders SET remaining=?,status=? WHERE id=?', (remaining,'open' if remaining else 'filled',order_id))

    def place(self, owner, side, price, quantity, client_id):
        p,q = order_units(side,price,quantity)
        if not isinstance(client_id,str) or not 1 <= len(client_id) <= 64:
            raise ExchangeError('Invalid request ID.')
        with self.write() as c:
            existing = c.execute('SELECT * FROM orders WHERE owner=? AND client_id=?',(owner,client_id)).fetchone()
            if existing:
                if (existing['side'],existing['price'],existing['quantity']) != (side,p,q):
                    raise ExchangeError('Request ID already used for a different order.')
                return existing['id']
            opposite = SELL if side == BUY else BUY
            book = c.execute("SELECT * FROM orders WHERE status='open' AND side=?",(opposite,)).fetchall()
            fills = plan(side,owner,p,q,book)
            self.change(c,owner,btc=-q if side==SELL else 0,usd=-p*q if side==BUY else 0)
            oid = c.execute('INSERT INTO orders(owner,side,price,quantity,remaining,status,client_id,created) VALUES (?,?,?,?,?,?,?,?)', (owner,side,p,q,q,'open',client_id,now())).lastrowid
            remaining = q
            for maker, take in fills:
                buyer = owner if side == BUY else maker['owner']
                seller = maker['owner'] if side == BUY else owner
                cost = maker['price']*take
                bid = p if side == BUY else maker['price']
                self.change(c,buyer,btc=take,usd=(bid-maker['price'])*take)
                self.change(c,seller,usd=cost)
                self.update_remaining(c,maker['id'],maker['remaining']-take)
                c.execute('INSERT INTO trades(maker,taker,buyer,seller,price,quantity,created) VALUES (?,?,?,?,?,?,?)',(maker['id'],oid,buyer,seller,maker['price'],take,now()))
                remaining -= take
            self.update_remaining(c,oid,remaining)
            return oid

    def cancel(self,owner,order_id):
        with self.write() as c:
            o = c.execute("SELECT * FROM orders WHERE id=? AND owner=? AND status='open'",(order_id,owner)).fetchone()
            if not o:
                raise ExchangeError('Open order not found.')
            self.change(c,owner,btc=o['remaining'] if o['side']==SELL else 0,usd=o['remaining']*o['price'] if o['side']==BUY else 0)
            c.execute("UPDATE orders SET status='cancelled' WHERE id=?",(order_id,))

    def snapshot(self,owner):
        with self.connect() as c:
            c.execute('BEGIN')
            w = c.execute('SELECT * FROM wallets WHERE owner=?',(owner,)).fetchone()
            if not w:
                raise ExchangeError('Wallet not found.')
            locked = c.execute("SELECT side,price,remaining FROM orders WHERE owner=? AND status='open'",(owner,)).fetchall()
            book = {}
            for side,direction in [(BUY,'DESC'),(SELL,'ASC')]:
                book[side] = [dict(x) for x in c.execute(f"SELECT id,price,remaining FROM orders WHERE side=? AND status='open' ORDER BY price {direction},id LIMIT 100",(side,))]
            return dict(wallet=dict(w),locked_btc=sum(o['remaining'] for o in locked if o['side']==SELL),locked_usd=sum(o['price']*o['remaining'] for o in locked if o['side']==BUY),book=book,orders=[dict(x) for x in c.execute('SELECT * FROM orders WHERE owner=? ORDER BY id DESC LIMIT 100',(owner,))],trades=[dict(x) for x in c.execute('SELECT * FROM trades WHERE buyer=? OR seller=? ORDER BY id DESC LIMIT 100',(owner,owner))])

    def totals(self):
        with self.connect() as c:
            c.execute('BEGIN')
            wallets = c.execute('SELECT btc,usd FROM wallets').fetchall()
            locked = c.execute("SELECT side,price,remaining FROM orders WHERE status='open'").fetchall()
            return (sum(w['btc'] for w in wallets)+sum(o['remaining'] for o in locked if o['side']==SELL),sum(w['usd'] for w in wallets)+sum(o['price']*o['remaining'] for o in locked if o['side']==BUY))
