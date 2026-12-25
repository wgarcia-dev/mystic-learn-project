import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse

from apps.common.core.models import BaseModel


class Notification(BaseModel):
    """Aviso dirigido a un usuario (respuestas, logros, eventos suscritos)."""

    public_id = models.UUIDField(
        default=uuid.uuid4, editable=False, unique=True, db_index=True
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    title = models.CharField(max_length=200)
    message = models.TextField(blank=True)
    link = models.CharField(max_length=500, blank=True)
    is_read = models.BooleanField(default=False)
    kind = models.CharField(
        max_length=30,
        default="info",
        help_text="Categoria visual de la notificacion.",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username} - {self.title}"

    def get_mark_read_url(self):
        return reverse(
            "notifications:mark_read", kwargs={"public_id": str(self.public_id)}
        )

    def get_absolute_url(self):
        return reverse("notifications:list")

    def mark_read(self):
        if not self.is_read:
            self.is_read = True
            self.save(update_fields=["is_read"])
