from django.conf import settings
from django.db import models

from apps.common.core.models import BaseModel


class CompletedLesson(BaseModel):
    awarded_xp = models.PositiveIntegerField(default=10, db_default=10)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="completed_lessons",
    )
    lesson = models.ForeignKey(
        "courses.Lesson", on_delete=models.CASCADE, related_name="completed_by_users"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "lesson"], name="unique_user_lesson_completion"
            )
        ]

    def __str__(self):
        return f"{self.user.username} completó la lección {self.lesson.id}"

    def get_absolute_url(self):
        return self.lesson.get_absolute_url()
