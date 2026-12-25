from django.conf import settings
from django.db import models

from apps.common.core.models import BaseModel
from apps.education.courses.models.course import Course
from apps.education.courses.models.module import Module


class Achievement(BaseModel):
    """Trofeo desbloqueado al superar por completo un módulo (nivel) del curso."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="achievements",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="achievements",
    )
    module = models.ForeignKey(
        Module,
        on_delete=models.CASCADE,
        related_name="achievements",
    )
    title = models.CharField(max_length=120)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "module"], name="unique_user_module_achievement"
            )
        ]
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.user.username} logró: {self.title}"

    def get_absolute_url(self):
        return self.course.get_absolute_url()
