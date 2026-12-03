"""Deterministic offline demonstration. Uses a temporary ledger, never real data."""
from tempfile import TemporaryDirectory
from pathlib import Path
from app.store import Store
from app.matching import display_usd,display_btc

def main():
    with TemporaryDirectory() as d:
        db=Store(Path(d)/'demo.sqlite3')
        for owner in ('alice','bob'): db.ensure_wallet(owner)
        initial=db.totals()
        db.place('alice','sell','50000','0.5','a1')
        db.place('bob','buy','51000','0.5','b1')
        for owner in ('alice','bob'):
            s=db.snapshot(owner);w=s['wallet']
            print(f"{owner}: {display_btc(w['btc'])} BTC | USD {display_usd(w['usd'])} | trades {len(s['trades'])}")
        assert db.totals()==initial
        print('Conservation OK. All assets are simulated.')
if __name__=='__main__': main()
