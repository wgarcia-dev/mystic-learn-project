import json
import uuid

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.views import View

from apps.common.core.http import json_error, json_success
from apps.education.courses.models import Lesson
from apps.learning.analytics.services import (
    record_event,
    record_heartbeat,
    start_session,
)


class AnalyticsJSONView(LoginRequiredMixin, View):
    """Authenticated, CSRF-protected JSON endpoint base."""

    def payload(self, request):
        try:
            if request.POST.get("payload"):
                data = json.loads(request.POST["payload"])
            else:
                data = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            raise ValueError("JSON invalido.")
        if not isinstance(data, dict):
            raise ValueError("El cuerpo JSON debe ser un objeto.")
        return data

    @staticmethod
    def error(message, *, status=400):
        return json_error(message=message, status=status)


class StartSessionView(AnalyticsJSONView):
    def post(self, request, *args, **kwargs):
        try:
            data = self.payload(request)
            lesson = Lesson.objects.filter(pk=data.get("lesson_id")).first()
            if lesson is None:
                return self.error("La leccion solicitada no existe.", status=404)
            session = start_session(user=request.user, lesson=lesson)
        except PermissionDenied as error:
            return self.error(str(error), status=403)
        except (TypeError, ValueError) as error:
            return self.error(str(error))
        return json_success(
            message="",
            data={
                "session_id": session.pk,
                "token": str(session.token),
                "started_at": session.started_at.isoformat(),
            },
        )


class HeartbeatView(AnalyticsJSONView):
    def post(self, request, *args, **kwargs):
        try:
            data = self.payload(request)
            session = record_heartbeat(
                user=request.user,
                token=kwargs["token"],
                elapsed_seconds=data.get("elapsed_seconds", 0),
                progress_percent=data.get("progress_percent", 0),
            )
        except PermissionDenied as error:
            return self.error(str(error), status=403)
        except (KeyError, TypeError, ValueError) as error:
            return self.error(str(error))
        return json_success(
            message="",
            data={
                "active_seconds": session.active_seconds,
                "max_progress_percent": session.max_progress_percent,
                "last_activity_at": session.last_activity_at.isoformat(),
            },
        )


class EventsView(AnalyticsJSONView):
    def post(self, request, *args, **kwargs):
        try:
            data = self.payload(request)
            event = record_event(
                user=request.user,
                token=kwargs["token"],
                event_id=uuid.UUID(data["event_id"]),
                kind=data["kind"],
                position_seconds=data.get("position_seconds", 0),
                metadata=data.get("metadata"),
            )
        except PermissionDenied as error:
            return self.error(str(error), status=403)
        except (KeyError, TypeError, ValueError) as error:
            return self.error(str(error))
        return json_success(
            message="",
            data={
                "event_id": str(event.event_id),
                "kind": event.kind,
                "position_seconds": event.position_seconds,
                "occurred_at": event.occurred_at.isoformat(),
            },
        )
