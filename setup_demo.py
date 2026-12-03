"""Prepare private development config without overwriting existing credentials."""
from pathlib import Path
import secrets
p=Path(__file__).resolve().parent/'.env'
try:
    with p.open('x',encoding='utf-8') as f:
        f.write('DJANGO_SECRET_KEY='+secrets.token_urlsafe(48)+'\nDJANGO_DEBUG=True\n')
except FileExistsError:
    print('.env already exists. Kept unchanged; ensure it has DJANGO_SECRET_KEY.')
else:
    p.chmod(0o600)
    print('Created private .env. Do not commit this file.')
