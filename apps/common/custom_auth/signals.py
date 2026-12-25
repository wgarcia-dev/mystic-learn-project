from django.conf import settings
from django.db.models.signals import post_save, pre_delete
from django.dispatch import receiver

from apps.common.custom_auth.models.profile import UserProfile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def ensure_user_profile(sender, instance, **kwargs):
    """Crea (o recupera) el UserProfile de todo usuario, en cualquier momento."""
    UserProfile.objects.get_or_create(user=instance)


@receiver(pre_delete, sender=settings.AUTH_USER_MODEL)
def reserve_deleted_identifiers(sender, instance, **kwargs):
    from apps.common.custom_auth.models.deleted_identity import (
        DeletedIdentity,
        identity_digest,
    )

    for field in ("username", "email"):
        value = getattr(instance, field)
        if value:
            DeletedIdentity.objects.get_or_create(digest=identity_digest(field, value))
