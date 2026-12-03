# Exchange Lab — BTC/USD Trading Simulator (v2.0.0)

[![Exchange simulator tests](https://github.com/vincenzogautieri/exchange/actions/workflows/test.yml/badge.svg)](https://github.com/vincenzogautieri/exchange/actions/workflows/test.yml)

[Read in English](README.md)

Simulatore didattico multiutente di un order book BTC/USD. Tutti i fondi sono virtuali. Nessun prezzo live, deposito, prelievo, exchange, blockchain o chiave privata reale. Progetto di portfolio, non piattaforma produttiva.

## Funzionalità

- Registrazione, login e logout Django, con protezione CSRF.
- 2 BTC e 100.000 USD virtuali per ogni account al primo accesso.
- Ordini **limite** (non ordini di mercato), priorità prezzo-tempo, prezzo di esecuzione del maker, esecuzioni parziali.
- Riserva fondi per gli ordini aperti, restituzione dell'eccedenza di prezzo e cancellazione degli ordini propri.
- Prevenzione dei self-cross (l'ordine in ingresso viene rifiutato), idempotenza per identificativo richiesta e controllo dei fondi.
- Storico ordini ed esecuzioni personali, book e wallet JSON. Nessuna metrica di profitto impropria.
- Ledger persistente SQLite, transazioni atomiche `BEGIN IMMEDIATE`, contabilità a unità intere (satoshi, centesimi di prezzo per BTC, USD in unità di 10^-10).
- Interfaccia web locale, CSS senza CDN, nessun servizio a pagamento.

## Architettura

`app/matching.py`: algoritmo puro; `app/store.py`: database, riserva, scambi e cancellazioni; `app/views.py`: integrazione Django; `app/templates/app/`: UI. Django 5.2 LTS gestisce autenticazione/sessioni; il ledger è indipendente da Django e usa SQLite tramite libreria standard. Due file DB separati: `auth-v2.sqlite3` e `data/trading-v2.sqlite3`. Conservare e ripristinare insieme entrambi a server spento. Non cancellare utenti dall'admin: i portafogli non hanno FK verso il database auth. Per resettare il laboratorio arrestare il server e archiviare **entrambi** i DB; non riusare i dati MongoDB originali. Nessuna migrazione dei dati v1. Non è compatibile con le vecchie semantiche di `match_order` o `/profit/` (ora wallet e trades, non P/L).

## Test senza dipendenze

```bash
python -m unittest app.test_matching -v
python demo.py
```

Verificati 21 test con Python 3.13 (concorrenza, rollback, precisione, 250 operazioni casuali, conservazione dei fondi). La demo produce Alice 1,5 BTC / 125.000 USD e Bob 2,5 BTC / 75.000 USD. Nessun dato esterno richiesto.

## Avvio in GitHub Codespaces (porta privata 8000)

```bash
python -m pip install -r requirements.txt
python setup_demo.py
export DJANGO_DEBUG=True
python manage.py check
python manage.py migrate --noinput
python manage.py test app.tests -v 2
python manage.py runserver 0.0.0.0:8000
```

Aprire Ports → 8000 → Private → Open in Browser. Il progetto usa la porta 8000 nel calcolo dell'host Codespaces e delle origini CSRF. Su computer locale usare `python manage.py runserver` e aprire http://127.0.0.1:8000. `setup_demo.py` non sovrascrive una configurazione esistente; non pubblicare `.env`. Il server di sviluppo è solo per demo private.

## Collaudo manuale

1. Registrare Alice e Bob con username fittizi, password demo uniche. Alice vende 0.5 BTC a 50000 USD/BTC: 0.5 BTC riservati, nessuna esecuzione. Fare logout.
2. Bob compra 0.5 BTC a 51000 USD/BTC: eseguito a 50000. Bob 2.5 BTC e 75000 USD; Alice 1.5 BTC e 125000 USD. Nessun saldo riservato. Verificare lo storico.
3. Bob inserisce buy 0.5 BTC a 40000: 20000 USD riservati; Cancel: restituzione. Provare quantità negativa e acquisto non finanziabile. Provare buy sotto il migliore ask: nessuno scambio.
4. Ricaricare la pagina e riavviare il server: saldi e ordini persistono.

## Risoluzione problemi Codespaces

Il proxy della porta privata può presentare `https://localhost:8000` come origine POST. Se necessario, in `exchange/settings.py` aggiungere questa origine a `CSRF_TRUSTED_ORIGINS` soltanto nel blocco di configurazione Codespaces e con `DEBUG` attivo. Mantenere middleware e token CSRF; non autorizzare origini generiche e non esporre pubblicamente il server di sviluppo. Dopo login/logout ricaricare la pagina corrente invece di reinviare un vecchio modulo. Durante il cambio utente in Safari è stato osservato un errore di token CSRF; una sessione privata separata ha consentito il collaudo dello scambio. Il cambio nello stesso browser seguito da un nuovo POST resta da confermare esplicitamente. Queste istruzioni non richiedono il passaggio a token CSRF nella sessione.

## Aggiornamento dalla v1

Backup del repository/dati prima di iniziare. Verificare la modifica architetturale prima del push; rimuovere soltanto le vecchie migrazioni MongoDB dell'app se presenti (non caricate nella revisione), conservandole nello storico Git. Non eseguire migrazioni contro un DB v1. Usare il nuovo schema SQLite da zero. Consultare `docs/ORIGINAL_REVIEW.md` e `CHANGELOG.md`.

## Stato delle verifiche e limiti

Il 1 dicembre 2026 il maintainer ha riportato 21 test motore/storage (0,932 s), 6 test web (4,747 s), pip check senza conflitti, Django system check e migrazioni riusciti in Codespaces (Python 3.14.2, Django 5.2.19). Collaudo browser: registrazione/login, matching, riserva, cancellazione e fondi insufficienti verificati; persistenza dopo riavvio confermata dal maintainer. La configurazione CSRF è stata corretta nel Codespace per l'errore di origine; vedere la sezione troubleshooting per il distinto errore di token. Il 3 dicembre 2026 tutti i 27 test automatici sono stati nuovamente superati dopo le modifiche alla configurazione. Anche il workflow GitHub Actions è stato completato con successo. Limiti: singolo mercato, ordini limite, niente P/L, nessuna quotazione reale, nessun fee/slippage di ordini market; massimo prezzo 1 milione USD/BTC e quantità 10 BTC. Le tabelle UI/API mostrano fino a 100 record per sezione; niente paginazione. SQLite serializza le scritture, non è un exchange ad alto throughput. Nessun audit indipendente, rate limiting login, deployment pubblico o test di carico industriali. Non utilizzare denaro reale o dati personali. Sviluppo assistito da AI, responsabilità di collaudo e comprensione del codice al maintainer.