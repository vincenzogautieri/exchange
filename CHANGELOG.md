# Changelog

## 2.0.0
- Replace legacy market-style orders with limit orders and price/time priority.
- Reserve funds; prevent double spending, negative balances and self-crosses.
- Exact integer accounting, atomic SQLite persistence, immutable execution history through application API, request deduplication and cancellation.
- Django 5.2 LTS and separate authentication/trading SQLite databases; removed Djongo dependency. No v1 data migration.
- Modernized UI, private Codespaces config, JSON endpoints, bilingual documentation.
- 21 engine/storage and six web tests passed in the maintainer’s Codespace (Python 3.14.2, Django 5.2.19).
- Manual browser checks: matching, reservation, cancellation, insufficient funds, restart persistence.
- Documented private Codespaces CSRF origin workaround and separate Safari token mismatch; final regression checks and CI pending.
