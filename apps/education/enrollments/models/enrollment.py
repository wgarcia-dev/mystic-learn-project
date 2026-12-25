from django.conf import settings
from django.db import models

from apps.common.core.models import BaseModel
from apps.education.courses.models.course import Course


class Enrollment(BaseModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enrollments"
    )
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="enrollments"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "course"], name="unique_user_course_enrollment"
            )
        ]

    def __str__(self):
        return f"{self.user.username} inscrito en {self.course.title}"

    def get_absolute_url(self):
        return self.course.get_absolute_url()
