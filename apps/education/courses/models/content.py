import os
import uuid
from urllib.parse import parse_qsl, urlparse

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse

from apps.common.core.storages import PrivateMediaStorage, PrivateVideoStorage
from apps.education.courses.fields import OrderField
from apps.education.courses.models.module import Module

private_media_storage = PrivateMediaStorage()


def _generated_upload_path(directory, filename):
    extension = os.path.splitext(filename)[1].lower()
    return f"courses/{directory}/{uuid.uuid4().hex}{extension}"


def generated_course_file_path(instance, filename):
    return _generated_upload_path("files", filename)


def generated_course_image_path(instance, filename):
    return _generated_upload_path("images", filename)


def generated_course_video_path(instance, filename):
    return _generated_upload_path("videos", filename)


def generated_question_image_path(instance, filename):
    return _generated_upload_path("question_images", filename)


def generated_question_video_path(instance, filename):
    return _generated_upload_path("question_videos", filename)


def generated_question_file_path(instance, filename):
    return _generated_upload_path("question_files", filename)


class Text(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="text_contents",
    )
    title = models.CharField(max_length=255)
    content = models.TextField()
    introduction = models.TextField(blank=True, default="")

    def __str__(self):
        return self.title


class Title(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="title_contents",
    )
    title = models.CharField(max_length=255)

    def __str__(self):
        return self.title


class Video(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="video_contents",
    )
    title = models.CharField(max_length=255)
    video_file = models.FileField(
        upload_to=generated_course_video_path,
        blank=True,
        null=True,
        storage=PrivateVideoStorage(),
    )
    url = models.URLField(blank=True)
    introduction = models.TextField(blank=True, default="")

    def __str__(self):
        return self.title

    @property
    def embed_url(self):
        """Devuelve una URL embebible para videos de YouTube/`.youtu.be`."""
        url = self.url or ""
        if not url:
            return ""
        if "youtu.be/" in url:
            video_id = url.rstrip("/").split("/")[-1]
        elif "youtube.com/watch" in url or "youtube.com/embed" in url:
            if "embed" in url:
                video_id = url.rstrip("/").split("/")[-1]
            else:
                video_id = dict(parse_qsl(urlparse(url).query)).get("v", "")
        else:
            return url
        if not video_id:
            return url
        return f"https://www.youtube.com/embed/{video_id}"


class Image(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="image_contents",
    )
    title = models.CharField(max_length=255)
    file = models.ImageField(upload_to=generated_course_image_path)
    introduction = models.TextField(blank=True, default="")

    def __str__(self):
        return self.title


class File(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="file_contents",
    )
    title = models.CharField(max_length=255)
    file = models.FileField(
        upload_to=generated_course_file_path, storage=private_media_storage
    )
    introduction = models.TextField(blank=True, default="")

    def __str__(self):
        return self.title


class Quiz(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quiz_contents",
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    maximum_points = models.PositiveIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1)]
    )
    minimum_points = models.PositiveIntegerField(null=True, blank=True)
    passing_score = models.PositiveIntegerField(
        default=50,
        validators=[MaxValueValidator(100)],
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(passing_score__lte=100),
                name="quiz_passing_score_lte_100",
            ),
            models.CheckConstraint(
                condition=models.Q(maximum_points__isnull=True)
                | models.Q(maximum_points__gte=1),
                name="quiz_maximum_points_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(minimum_points__isnull=True)
                | (
                    models.Q(maximum_points__isnull=False)
                    & models.Q(minimum_points__lte=models.F("maximum_points"))
                ),
                name="quiz_minimum_within_maximum",
            ),
        ]

    def __str__(self):
        return self.title

    @property
    def effective_maximum(self):
        return self.maximum_points or self.questions.count()

    @property
    def effective_minimum(self):
        from decimal import Decimal

        if self.minimum_points is not None:
            return Decimal(self.minimum_points)
        return Decimal(self.effective_maximum) * self.passing_score / 100


class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    text = models.CharField(max_length=500)
    image = models.ImageField(
        upload_to=generated_question_image_path, blank=True, null=True
    )
    video = models.FileField(
        upload_to=generated_question_video_path,
        blank=True,
        null=True,
        storage=PrivateVideoStorage(),
    )
    attachment = models.FileField(
        upload_to=generated_question_file_path,
        blank=True,
        null=True,
        storage=private_media_storage,
    )
    order = OrderField(blank=True, null=True, for_fields=["quiz"])

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.text


class Choice(models.Model):
    question = models.ForeignKey(
        Question, on_delete=models.CASCADE, related_name="choices"
    )
    text = models.CharField(max_length=255)
    is_correct = models.BooleanField(default=False)
    order = OrderField(blank=True, null=True, for_fields=["question"])

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.text


class Lesson(models.Model):
    experience_points = models.PositiveIntegerField(
        default=10, db_default=10, verbose_name="Experiencia al completar (XP)"
    )
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="lessons")
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    order = OrderField(blank=True, null=True, for_fields=["module"])
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]
        unique_together = [["module", "order"]]

    def __str__(self):
        return self.title

    @property
    def course(self):
        return self.module.course

    def get_absolute_url(self):
        return self.get_editor_url()

    def get_editor_url(self):
        return reverse("courses:lesson_editor", kwargs={"pk": self.pk})

    def get_update_url(self):
        return reverse("courses:lesson_update", kwargs={"pk": self.pk})

    def get_delete_url(self):
        return reverse("courses:lesson_delete", kwargs={"pk": self.pk})

    def get_publication_url(self):
        return reverse("courses:lesson_publication", kwargs={"pk": self.pk})

    def get_block_reorder_url(self):
        return reverse("courses:block_reorder", kwargs={"lesson_id": self.pk})

    def get_block_create_url(self, block_type):
        return reverse(
            "courses:block_create",
            kwargs={
                "slug": self.course.slug,
                "lesson_id": self.pk,
                "block_type": block_type,
            },
        )


class QuizAttempt(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quiz_attempts",
    )
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="attempts")
    block = models.ForeignKey(
        "courses.LessonBlock", on_delete=models.CASCADE, related_name="attempts"
    )
    score = models.PositiveIntegerField(default=0)
    passed = models.BooleanField(default=False)
    responses = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username} - {self.quiz.title}: {self.score}%"


# Nombre histórico conservado solo para resolver imports/URLs antiguas. No existe
# un modelo ni una relación directa Module -> Content en el esquema final.
from apps.education.courses.models.block import LessonBlock as Content  # noqa: E402
