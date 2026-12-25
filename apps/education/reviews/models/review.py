import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse

from apps.common.core.models import BaseModel
from apps.education.courses.models.course import Course


class Review(BaseModel):
    public_id = models.UUIDField(
        default=uuid.uuid4, editable=False, unique=True, db_index=True
    )

    lesson = models.ForeignKey(
        "courses.Lesson",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="comments",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, related_name="replies", null=True, blank=True
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)], null=True, blank=True
    )
    comment = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "course"],
                condition=Q(parent__isnull=True) & Q(rating__isnull=False),
                name="unique_user_course_review",
            )
        ]

    def __str__(self):
        return f"{self.user.username} - {self.course.title}: {self.rating}"

    def get_delete_url(self):
        return reverse("reviews:delete", kwargs={"public_id": str(self.public_id)})

    def get_absolute_url(self):
        return f"{self.course.get_absolute_url()}#comment-{self.pk}"

    def clean(self):
        super().clean()
        if self.lesson_id and (
            self.lesson.module.course_id != self.course_id or self.rating is not None
        ):
            raise ValidationError(
                "Los comentarios de lección pertenecen a su curso y no admiten puntuación."
            )
        if self.parent_id and self.parent.lesson_id != self.lesson_id:
            raise ValidationError(
                {"parent": "La respuesta debe pertenecer a la misma conversación."}
            )
        if self.parent_id and self.parent.course_id != self.course_id:
            raise ValidationError(
                {"parent": "El comentario padre debe pertenecer al mismo curso."}
            )
