from django.urls import path

from apps.learning.analytics.views import (
    EventsView,
    HeartbeatView,
    StartSessionView,
)

app_name = "analytics"

urlpatterns = [
    path("sessions/start/", StartSessionView.as_view(), name="start_session"),
    path("sessions/<uuid:token>/heartbeat/", HeartbeatView.as_view(), name="heartbeat"),
    path("sessions/<uuid:token>/events/", EventsView.as_view(), name="events"),
]
