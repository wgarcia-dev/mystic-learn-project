from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.urls import reverse

from apps.common.core.models import BaseModel


class CustomUserManager(UserManager):
    """Manager personalizado para asignar automáticamente el rol de Admin a superusuarios."""

    def create_superuser(self, username, email, password, **extra_fields):
        """Crea un superusuario con el rol de Administrador por defecto."""
        extra_fields["role"] = "admin"
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser, BaseModel):
    verification_pending = models.BooleanField(default=False, db_default=False)
    password_setup_pending = models.BooleanField(default=False, db_default=False)

    def clean(self):
        super().clean()
        self._validate_identifiers()

    def _validate_identifiers(self):
        from django.core.exceptions import ValidationError

        from .deleted_identity import validate_identity

        errors = {}
        for field in ("username", "email"):
            try:
                validate_identity(field, getattr(self, field))
            except ValidationError as error:
                errors[field] = error.messages
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self._state.adding:
            self._validate_identifiers()
        return super().save(*args, **kwargs)

    class Role(models.TextChoices):
        STUDENT = "student", "Estudiante"
        ASSISTANT = "assistant", "Ayudante / Moderador"
        INSTRUCTOR = "instructor", "Instructor"
        ADMIN = "admin", "Administrador"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)

    objects = CustomUserManager()

    @property
    def is_instructor_user(self):
        return self.role in {self.Role.INSTRUCTOR, self.Role.ADMIN} or self.is_superuser

    @property
    def is_admin_user(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    def __str__(self):
        return self.get_full_name() or self.username

    def get_absolute_url(self):
        return reverse("custom_auth:profile_view", kwargs={"username": self.username})

    def get_admin_role_url(self):
        return reverse(
            "management:user_role_update", kwargs={"username": self.username}
        )

    def get_admin_status_url(self):
        return reverse(
            "management:user_status_update", kwargs={"username": self.username}
        )

    def get_admin_delete_url(self):
        return reverse("management:user_delete", kwargs={"username": self.username})
