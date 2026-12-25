from django.conf import settings
from django.db import models

from apps.common.core.models import BaseModel
from apps.education.courses.models import Course, Lesson
from apps.learning.progress.models.progress_tracking import CompletedLesson


class CourseProgress(BaseModel):
    class StatusChoices(models.TextChoices):
        NOT_STARTED = "not_started", "No iniciado"
        IN_PROGRESS = "in_progress", "En progreso"
        COMPLETED = "completed", "Completado"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="course_progresses",
    )
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="user_progresses"
    )
    status = models.CharField(
        max_length=20, choices=StatusChoices.choices, default=StatusChoices.NOT_STARTED
    )
    percentage = models.FloatField(default=0.0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "course"], name="unique_user_course_progress"
            )
        ]

    def update_percentage(self):
        consumable = Lesson.objects.filter(
            module__course=self.course,
            is_published=True,
            blocks__isnull=False,
        ).distinct()
        total = consumable.count()
        completed = (
            CompletedLesson.objects.filter(
                user=self.user,
                lesson__module__course=self.course,
                lesson__is_published=True,
                lesson__blocks__isnull=False,
            )
            .distinct()
            .count()
        )
        self.percentage = round((completed / total) * 100, 2) if total else 0.0
        if self.percentage == 100.0:
            self.status = self.StatusChoices.COMPLETED
        elif self.percentage > 0:
            self.status = self.StatusChoices.IN_PROGRESS
        else:
            self.status = self.StatusChoices.NOT_STARTED
        self.save(update_fields=["percentage", "status", "updated_at"])

    def __str__(self):
        return f"{self.user.username} - {self.course.title}: {self.percentage}%"

    def get_absolute_url(self):
        return self.course.get_absolute_url()
