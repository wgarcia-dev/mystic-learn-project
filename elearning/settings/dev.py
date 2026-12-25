from elearning.settings.base import *

from decouple import config
from django.core.exceptions import ImproperlyConfigured

DEBUG = True
LOCAL_PAYMENT_MODE = config("LOCAL_PAYMENT_MODE", default="stripe").lower()
if LOCAL_PAYMENT_MODE not in {"demo", "stripe"}:
    raise ImproperlyConfigured("LOCAL_PAYMENT_MODE debe ser 'demo' o 'stripe'.")
ALLOW_DEMO_PAYMENTS = LOCAL_PAYMENT_MODE == "demo"
if ALLOW_DEMO_PAYMENTS:
    STRIPE_PUBLIC_KEY = ""
    STRIPE_SECRET_KEY = ""
    STRIPE_WEBHOOK_SECRET = ""
EMAIL_BACKEND = config(
    "EMAIL_DELIVERY_BACKEND", default="django.core.mail.backends.smtp.EmailBackend"
)
ALLOWED_HOSTS = []
SECRET_KEY = "django-insecure-!yl9xie$*4!^m9e3#o27+ajp)uw_$#&*&$wv^m@y9fc$jlax2s"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": config("DB_NAME", default=str(BASE_DIR / "db.sqlite3")),
    }
}
