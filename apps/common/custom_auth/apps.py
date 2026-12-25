from django.apps import AppConfig


class CustomAuthConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.common.custom_auth"

    def ready(self):
        import apps.common.custom_auth.signals
