from django.conf import settings
from django.db import models

from apps.common.core.models import BaseModel


class UserProfile(BaseModel):
    """Perfil universal para todos los jugadores (estudiante, ayudante, instructor, admin)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    avatar = models.ImageField(upload_to="avatars/", blank=True, null=True)
    bio = models.TextField(blank=True)
    social_links = models.JSONField(default=dict, blank=True)

    @property
    def is_instructor(self):
        return self.user.is_instructor_user

    def get_social_link(self, key):
        return self.social_links.get(key, "")

    def __str__(self):
        return f"Perfil de {self.user.get_full_name() or self.user.username}"

    def get_absolute_url(self):
        return self.user.get_absolute_url()
