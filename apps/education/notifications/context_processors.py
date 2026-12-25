from apps.education.notifications.services import unread_count


def unread_notifications(request):
    """Contexto global: contador y últimas notificaciones sin leer para la navbar."""
    if not request.user.is_authenticated:
        return {"unread_count": 0, "latest_notifications": []}

    latest = request.user.notifications.select_related("user")[:5]
    return {
        "unread_count": unread_count(request.user),
        "latest_notifications": latest,
    }
