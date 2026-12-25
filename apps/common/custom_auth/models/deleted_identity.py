import hashlib
import unicodedata

from django.db import models


def identity_digest(kind, value):
    normalized = unicodedata.normalize("NFKC", value).strip().casefold()
    return hashlib.sha256(f"{kind}:{normalized}".encode()).hexdigest()


class DeletedIdentity(models.Model):
    """Reserve deleted account identifiers without retaining their plain text."""

    digest = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)


def validate_identity(kind, value):
    from django.core.exceptions import ValidationError

    if (
        value
        and DeletedIdentity.objects.filter(digest=identity_digest(kind, value)).exists()
    ):
        raise ValidationError("Este identificador no está disponible.")
