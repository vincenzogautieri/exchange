"""Local/private Codespaces demo settings; not a public deployment config."""
import os
from pathlib import Path
from dotenv import load_dotenv
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY')
if not SECRET_KEY or SECRET_KEY == 'replace_with_random_key':
    raise RuntimeError('Set DJANGO_SECRET_KEY in .env or environment.')
DEBUG = os.getenv('DJANGO_DEBUG','False').lower() == 'true'
ALLOWED_HOSTS = ['localhost','127.0.0.1','[::1]']
CSRF_TRUSTED_ORIGINS = []
if os.getenv('CODESPACE_NAME') and os.getenv('GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN'):
    host = os.environ['CODESPACE_NAME'] + '-8000.' + os.environ['GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN']
    ALLOWED_HOSTS.append(host)
    CSRF_TRUSTED_ORIGINS.append('https://' + host)
    if DEBUG:
        CSRF_TRUSTED_ORIGINS.append('https://localhost:8000')
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
INSTALLED_APPS = ['app','django.contrib.admin','django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django.contrib.messages','django.contrib.staticfiles']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware','django.contrib.sessions.middleware.SessionMiddleware','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','django.contrib.messages.middleware.MessageMiddleware','django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF = 'exchange.urls'
TEMPLATES = [{'BACKEND':'django.template.backends.django.DjangoTemplates','DIRS':[],'APP_DIRS':True,'OPTIONS':{'context_processors':['django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages']}}]
WSGI_APPLICATION = 'exchange.wsgi.application'
DATABASES = {'default':{'ENGINE':'django.db.backends.sqlite3','NAME':BASE_DIR/'auth-v2.sqlite3'}}
TRADING_DB = BASE_DIR/'data'/'trading-v2.sqlite3'
AUTH_PASSWORD_VALIDATORS = [{'NAME':'django.contrib.auth.password_validation.'+v} for v in ['UserAttributeSimilarityValidator','MinimumLengthValidator','CommonPasswordValidator','NumericPasswordValidator']]
LANGUAGE_CODE='en-us'
TIME_ZONE='UTC'
USE_TZ=True
USE_I18N=True
STATIC_URL='/static/'
DEFAULT_AUTO_FIELD='django.db.models.BigAutoField'
LOGIN_URL='login'
SESSION_COOKIE_HTTPONLY=True
SESSION_COOKIE_SAMESITE='Lax'
CSRF_COOKIE_SAMESITE='Lax'
DATA_UPLOAD_MAX_MEMORY_SIZE=64*1024
X_FRAME_OPTIONS='DENY'
