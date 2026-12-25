from django.contrib.auth.management.commands.createsuperuser import (
    Command as BaseCommand,
)
from django.core.management.base import CommandError


class Command(BaseCommand):
    def handle(self, *args, **options):
        if (
            self.UserModel._default_manager.db_manager(
                options.get("database", "default")
            )
            .filter(is_superuser=True)
            .exists()
        ):
            raise CommandError(
                "Ya existe un superadministrador. Crea administradores desde el panel o recupera el acceso a la cuenta existente."
            )
        return super().handle(*args, **options)
