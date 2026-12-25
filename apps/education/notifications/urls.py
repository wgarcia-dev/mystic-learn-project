from django.urls import path

from apps.education.notifications.views import (
    NotificationCountView,
    NotificationListView,
    NotificationMarkReadView,
)

app_name = "notifications"

urlpatterns = [
    path("count/", NotificationCountView.as_view(), name="count"),
    path("", NotificationListView.as_view(), name="list"),
    path(
        "<uuid:public_id>/read/", NotificationMarkReadView.as_view(), name="mark_read"
    ),
]
