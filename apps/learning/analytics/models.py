import uuid

from django.conf import settings
from django.db import models

User = settings.AUTH_USER_MODEL


class LegacyLearningSessionArchive(models.Model):
    """Conserva sesiones antiguas cuyo contenido de origen ya no existe."""

    original_session_id = models.PositiveBigIntegerField(unique=True)
    user_id = models.PositiveBigIntegerField()
    related_content_type = models.CharField(max_length=100)
    related_content_id = models.PositiveIntegerField()
    token = models.UUIDField()
    started_at = models.DateTimeField()
    last_activity_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    active_seconds = models.PositiveIntegerField(default=0)
    max_progress_percent = models.PositiveIntegerField(default=0)
    completed_at = models.DateTimeField(null=True, blank=True)
    events = models.JSONField(default=list)
    reason = models.CharField(max_length=80)
    archived_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["original_session_id"]


class LearningSession(models.Model):
    """Registra una sesión de aprendizaje activa de un estudiante."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="learning_sessions"
    )
    lesson = models.ForeignKey(
        "courses.Lesson", on_delete=models.CASCADE, related_name="learning_sessions"
    )
    token = models.UUIDField(unique=True, default=uuid.uuid4)
    started_at = models.DateTimeField(auto_now_add=True)
    last_activity_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    active_seconds = models.PositiveIntegerField(default=0)
    max_progress_percent = models.PositiveIntegerField(default=0)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "lesson"],
                condition=models.Q(ended_at__isnull=True),
                name="unique_open_learning_session",
            ),
        ]
        indexes = [
            models.Index(
                fields=["lesson", "started_at"], name="analytics_l_lesson__b7bb17_idx"
            ),
            models.Index(
                fields=["user", "lesson"], name="analytics_l_user_id_83546f_idx"
            ),
        ]

    def __str__(self):
        return f"Session {self.pk} - {self.user.username}"


class LearningEvent(models.Model):
    """Eventos significativos dentro de una sesión de aprendizaje."""

    EVENT_KINDS = [
        ("start", "Start"),
        ("pause", "Pause"),
        ("resume", "Resume"),
        ("seek", "Seek"),
        ("complete", "Complete"),
        ("abandon", "Abandon"),
    ]

    session = models.ForeignKey(
        LearningSession, on_delete=models.CASCADE, related_name="events"
    )
    event_id = models.UUIDField(unique=True, default=uuid.uuid4)
    kind = models.CharField(max_length=20, choices=EVENT_KINDS)
    occurred_at = models.DateTimeField(auto_now_add=True)
    position_seconds = models.PositiveIntegerField(default=0)
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["occurred_at"]
        indexes = [
            models.Index(fields=["session", "occurred_at"]),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} at {self.occurred_at}"
