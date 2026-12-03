# Exchange Lab — BTC/USD Trading Simulator (v2.0.0)

[![Exchange simulator tests](https://github.com/vincenzogautieri/exchange/actions/workflows/test.yml/badge.svg)](https://github.com/vincenzogautieri/exchange/actions/workflows/test.yml)

[Leggi in italiano](README.it.md)

Educational multi-user limit-order trading simulator. All balances and prices are simulated; no real wallets, exchange APIs, blockchain, deposits or withdrawals. Intended for research, learning and a professional portfolio, not production trading.

## Features

- Django registration, login and POST logout with CSRF protection.
- Initial virtual balance: 2 BTC and USD 100,000 per account on first access.
- Limit orders, price/time priority, maker-price execution and partial fills.
- Reserved funds, price-improvement refunds, owner-only cancellation, self-cross rejection and request idempotency.
- Personal order/execution history, JSON order book and wallet endpoints. No misleading P/L metric.
- Exact integer ledger: satoshis, price in USD cents/BTC and quote units of 10^-10 USD.
- Atomic SQLite writes using `BEGIN IMMEDIATE`, local UI without CDNs.

## Architecture

`app/matching.py` pure matching; `app/store.py` transactional trading ledger; `app/views.py` Django integration; `app/templates/app/` UI. Django 5.2 LTS handles auth/session storage in `auth-v2.sqlite3`; the trading ledger is independent in `data/trading-v2.sqlite3`. Preserve and restore both together with the server stopped; do not delete accounts in admin because there is no cross-database foreign key. For a lab reset archive both databases together. No MongoDB data migration or backwards compatibility with the original market-style matching interface. `/profit/` is retained as a route for wallet/execution information, not P/L.

## Offline verification

```bash
python -m unittest app.test_matching -v
python demo.py
```

21 engine/storage tests and the demo passed on Python 3.13, including concurrent reservations, rollback and a seeded sequence of 250 operations with exact asset conservation. Alice finishes with 1.5 BTC / USD 125,000 and Bob with 2.5 BTC / USD 75,000.

## Run in private GitHub Codespaces

```bash
python -m pip install -r requirements.txt
python setup_demo.py
export DJANGO_DEBUG=True
python manage.py check
python manage.py migrate --noinput
python manage.py test app.tests -v 2
python manage.py runserver 0.0.0.0:8000
```

Open the **private** forwarded port 8000 in the browser. The Codespaces host/CSRF origin configuration assumes port 8000. For local testing, use `python manage.py runserver` and http://127.0.0.1:8000. `setup_demo.py` creates a random local secret without overwriting an existing `.env`. Never commit credentials or runtime databases. Django's development server is not a public hosting solution.

## Manual demo

1. Register Alice and Bob using fictitious usernames and unique demo passwords. Alice places a sell order for 0.5 BTC at USD 50,000/BTC. It reserves 0.5 BTC without an execution.
2. Sign out and sign in as Bob. Submit a buy for 0.5 BTC at USD 51,000/BTC. It executes at the maker price of USD 50,000. Bob has 2.5 BTC and USD 75,000; Alice has 1.5 BTC and USD 125,000. Check execution history.
3. Bob submits a buy for 0.5 BTC at USD 40,000; USD 20,000 is reserved. Cancel to recover it. Try negative inputs and an unaffordable order. Restart the server to check persistence.

## Codespaces troubleshooting

The private Codespaces proxy may report `https://localhost:8000` as the POST origin. In `exchange/settings.py`, only within the Codespaces host configuration and with `DEBUG` enabled, add this origin to `CSRF_TRUSTED_ORIGINS` if needed. Keep CSRF middleware and form tokens enabled; do not use wildcard origins or expose the development server publicly. After a login or logout, reload the current page rather than resubmitting an old form. A CSRF token mismatch was observed when switching users in Safari; a separate private browser session allowed the manual trade to complete. Same-browser switching with a fresh POST still needs explicit confirmation. No session-based CSRF change is required by these instructions.

## Upgrading from v1

Back up the repository and any existing data. Review and test before pushing the architectural change. Remove legacy MongoDB app migrations if present (not included in reviewed uploads); retain history. Do not run these commands against the old database. Use the new SQLite schema from scratch. See `CHANGELOG.md` and `docs/ORIGINAL_REVIEW.md`.

## Verification status and limitations

On 2026-12-01, the maintainer reported 21 engine/storage tests (0.932 s), six Django integration tests (4.747 s), clean pip check, Django system check and successful migrations in Codespaces (Python 3.14.2, Django 5.2.19). Browser checks confirmed registration/login, matching, reservation, cancellation and insufficient funds; persistence after restart was reported by the maintainer. The initial CSRF origin issue was addressed in the Codespace; see troubleshooting for the separate token mismatch. On 2026-12-03, all 27 automated tests passed again after the configuration changes. GitHub Actions completed successfully. Single pair, limit orders only, no P/L or market feed, no fees, price cap USD 1m/BTC and quantity cap 10 BTC; UI/API show up to 100 records per section without pagination. SQLite serializes writes; no throughput guarantee, independent security audit, login rate limiting or public deployment. AI-assisted development; maintainers should understand and verify the code themselves. Use only synthetic data and virtual funds.