from urllib.parse import urlparse

from decouple import Csv, config
from django.core.exceptions import ImproperlyConfigured

from elearning.settings.base import *

DEBUG = False
SECRET_KEY = config("DJANGO_SECRET_KEY")
ALLOWED_HOSTS = config("ALLOWED_HOSTS", cast=Csv())
PUBLIC_BASE_URL = config("PUBLIC_BASE_URL", default="").rstrip("/")
_public_base_url = urlparse(PUBLIC_BASE_URL)
if (
    not PUBLIC_BASE_URL
    or _public_base_url.scheme != "https"
    or not _public_base_url.netloc
    or _public_base_url.username
    or _public_base_url.password
    or _public_base_url.query
    or _public_base_url.fragment
):
    raise ImproperlyConfigured("PUBLIC_BASE_URL must be an absolute HTTPS URL.")

DATABASES = {
    "default": {
        "ENGINE": config("DB_ENGINE", default="django.db.backends.sqlite3"),
        "NAME": config("DB_NAME", default=str(BASE_DIR / "db.sqlite3")),
        "USER": config("DB_USER", default=""),
        "PASSWORD": config("DB_PASSWORD", default=""),
        "HOST": config("DB_HOST", default=""),
        "PORT": config("DB_PORT", default=""),
    }
}

STRIPE_WEBHOOK_SECRET = config("STRIPE_WEBHOOK_SECRET")
ALLOW_UNSIGNED_STRIPE_WEBHOOKS = False
ALLOW_DEMO_PAYMENTS = False

INSTALLED_APPS = [app for app in INSTALLED_APPS if app != "django_browser_reload"]
MIDDLEWARE = [
    middleware
    for middleware in MIDDLEWARE
    if middleware != "django_browser_reload.middleware.BrowserReloadMiddleware"
]

STATIC_ROOT = BASE_DIR / "staticfiles"
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
