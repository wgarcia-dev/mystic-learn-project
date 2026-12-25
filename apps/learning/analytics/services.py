import uuid

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from apps.learning.analytics.models import LearningEvent, LearningSession
from apps.learning.analytics.policies import require_enrolled_student
from apps.learning.progress.services import complete_lesson


@transaction.atomic
def start_session(*, user, lesson) -> LearningSession:
    """Create or reuse the user's active session for one enrolled lesson."""
    require_enrolled_student(user, lesson)
    session, created = LearningSession.objects.get_or_create(
        user=user,
        lesson=lesson,
        ended_at__isnull=True,
        defaults={"token": uuid.uuid4(), "last_activity_at": timezone.now()},
    )
    if not created:
        session.last_activity_at = timezone.now()
        session.save(update_fields=["last_activity_at"])
    else:
        LearningEvent.objects.create(
            session=session,
            event_id=uuid.uuid5(session.token, "start"),
            kind="start",
        )
    return session


def _active_session(*, user, token: uuid.UUID) -> LearningSession:
    try:
        session = (
            LearningSession.objects.select_for_update()
            .select_related("lesson__module__course")
            .get(user=user, token=token, ended_at__isnull=True)
        )
    except LearningSession.DoesNotExist as error:
        raise PermissionDenied(
            "No tienes acceso a esta sesion de aprendizaje."
        ) from error
    require_enrolled_student(user, session.lesson)
    return session


@transaction.atomic
def record_heartbeat(
    *, user, token: uuid.UUID, elapsed_seconds: int, progress_percent: float
) -> LearningSession:
    """Persist a bounded active-time heartbeat for the session owner only."""
    session = _active_session(user=user, token=token)
    progress_percent = max(0, min(100, float(progress_percent)))
    now = timezone.now()
    observed_seconds = max(int((now - session.last_activity_at).total_seconds()), 0)
    requested_seconds = min(max(int(elapsed_seconds), 0), 30)
    session.active_seconds += min(requested_seconds, observed_seconds)
    session.last_activity_at = now
    session.max_progress_percent = max(session.max_progress_percent, progress_percent)
    session.save(
        update_fields=["active_seconds", "last_activity_at", "max_progress_percent"]
    )
    return session


def record_event(
    *,
    user,
    token: uuid.UUID,
    event_id: uuid.UUID,
    kind: str,
    position_seconds: int = 0,
    metadata: dict | None = None,
) -> LearningEvent:
    """Persist an idempotent event for the session owner only."""
    if kind not in dict(LearningEvent.EVENT_KINDS):
        raise ValueError("Tipo de evento invalido.")
    with transaction.atomic():
        existing = (
            LearningEvent.objects.select_related("session")
            .filter(event_id=event_id)
            .first()
        )
        if existing is not None:
            if existing.session.user_id == user.pk and existing.session.token == token:
                return existing
            raise PermissionDenied(
                "El evento no pertenece a esta sesion de aprendizaje."
            )
        session = (
            LearningSession.objects.select_for_update()
            .select_related("lesson__module__course")
            .filter(user=user, token=token, ended_at__isnull=True)
            .first()
        )
        if session is None:
            raise PermissionDenied("No tienes acceso a esta sesion de aprendizaje.")
        require_enrolled_student(user, session.lesson)
        event, created = LearningEvent.objects.get_or_create(
            session=session,
            event_id=event_id,
            defaults={
                "kind": kind,
                "position_seconds": max(int(position_seconds), 0),
                "metadata": metadata or {},
            },
        )
        if created and kind == "complete" and session.completed_at is None:
            now = timezone.now()
            session.completed_at = now
            session.ended_at = now
            session.save(update_fields=["completed_at", "ended_at"])
            complete_lesson(user, session.lesson)
        elif created and kind == "abandon" and session.ended_at is None:
            session.ended_at = timezone.now()
            session.save(update_fields=["ended_at"])
        return event


@transaction.atomic
def complete_active_learning_sessions(*, user, lesson) -> int:
    """Close tracked sessions after another canonical progress path completes a lesson."""
    sessions = list(
        LearningSession.objects.select_for_update().filter(
            user=user,
            lesson=lesson,
            ended_at__isnull=True,
        )
    )
    now = timezone.now()
    for session in sessions:
        LearningEvent.objects.get_or_create(
            session=session,
            event_id=uuid.uuid5(session.token, "complete"),
            defaults={"kind": "complete"},
        )
        session.completed_at = now
        session.ended_at = now
        session.save(update_fields=["completed_at", "ended_at"])
    return len(sessions)
