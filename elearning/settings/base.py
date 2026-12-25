from pathlib import Path

from decouple import config

BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Aplicaciones instaladas
INSTALLED_APPS = [
    # Se carga antes de autenticación para priorizar el comando de superusuario único.
    "apps.common.custom_auth.apps.CustomAuthConfig",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.learning.certificates.apps.CertificatesConfig",
    "apps.common.core.apps.CoreConfig",
    "apps.commerce.payments.apps.PaymentsConfig",
    "apps.commerce.billing.apps.BillingConfig",
    "apps.education.courses.apps.CoursesConfig",
    "apps.learning.analytics.apps.AnalyticsConfig",
    "apps.education.enrollments.apps.EnrollmentsConfig",
    "apps.learning.progress.apps.ProgressConfig",
    "apps.education.reviews.apps.ReviewsConfig",
    "apps.education.notifications.apps.NotificationsConfig",
    "apps.admin.management.apps.ManagementConfig",
    "django.contrib.sites",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "django_browser_reload",
]

# Intermediarios
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "elearning.middleware.ErrorPagesMiddleware",
    "elearning.middleware.NamespacedSessionMiddleware",
    "django_browser_reload.middleware.BrowserReloadMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]

SITE_ID = 1
ACCOUNT_ADAPTER = "apps.common.custom_auth.adapters.AccountAdapter"
SOCIALACCOUNT_ADAPTER = "apps.common.custom_auth.adapters.SocialAccountAdapter"

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

SOCIALACCOUNT_LOGIN_ON_GET = True

# Plantillas
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.education.notifications.context_processors.unread_notifications",
            ],
        },
    },
]

# Internacionalización y zona horaria
LANGUAGE_CODE = "es-es"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

ROOT_URLCONF = "elearning.urls"
WSGI_APPLICATION = "elearning.wsgi.application"

# Validación de contraseñas
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# modelo de usuario
AUTH_USER_MODEL = "custom_auth.User"

# Archivos estáticos y de medios
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
PRIVATE_MEDIA_ROOT = BASE_DIR / "private_media"
PUBLIC_BASE_URL = config("PUBLIC_BASE_URL", default="http://localhost:8000").rstrip("/")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Autenticación
LOGIN_URL = "custom_auth:login"
LOGIN_REDIRECT_URL = "courses:course_list"
LOGOUT_REDIRECT_URL = "core:index"

# correo
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = "smtp.gmail.com"
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = config("EMAIL_BACKEND")
EMAIL_HOST_PASSWORD = config("EMAIL_BACKEND_PASSWORD")
DEFAULT_FROM_EMAIL = config("EMAIL_BACKEND")

# cookies
SESSION_COOKIE_NAME = "sessionid"  # Sesión del sitio principal
ADMIN_SESSION_COOKIE_NAME = "admin_sessionid"  # Sesión aislada del panel admin
ADMIN_URL = "/secret-system-portal-99/"
SESSION_COOKIE_AGE = 3600
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = False

# Autenticación con Google
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "APP": {
            "client_id": config("GOOGLE_CLIENT_ID"),
            "secret": config("GOOGLE_CLIENT_SECRET"),
            "key": "",
        },
        "SCOPE": [
            "profile",
            "email",
        ],
        "AUTH_PARAMS": {
            "access_type": "online",
        },
    }
}

STRIPE_PUBLIC_KEY = config("STRIPE_PUBLIC_KEY")
STRIPE_SECRET_KEY = config("STRIPE_SECRET_KEY")
STRIPE_WEBHOOK_SECRET = config("STRIPE_WEBHOOK_SECRET", default="")
ALLOW_UNSIGNED_STRIPE_WEBHOOKS = config(
    "ALLOW_UNSIGNED_STRIPE_WEBHOOKS", default=False, cast=bool
)
ALLOW_DEMO_PAYMENTS = False
