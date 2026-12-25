from apps.education.notifications.email_services import send_outbound_email
from apps.education.notifications.models import Notification


def notify(user, title, message="", link="", kind="info"):
    """Create an in-app notification; email delivery remains a separate concern."""
    if not user or not user.is_authenticated:
        return None
    return Notification.objects.create(
        user=user,
        title=title,
        message=message,
        link=link,
        kind=kind,
    )


def unread_count(user):
    if not user or not user.is_authenticated:
        return 0
    return Notification.objects.filter(user=user, is_read=False).count()


__all__ = ["notify", "send_outbound_email", "unread_count"]
