from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.urls import reverse

from apps.education.courses.fields import OrderField


class LessonBlockManager(models.Manager):
    def create(self, **kwargs):
        module = kwargs.pop("module", None)
        if module is not None and kwargs.get("lesson") is None:
            lesson_order = kwargs.pop("order", None)
            if (
                lesson_order is not None
                and module.lessons.filter(order=lesson_order).exists()
            ):
                lesson_order = None
            item = None
            content_type = kwargs.get("content_type")
            object_id = kwargs.get("object_id")
            if content_type is not None and object_id is not None:
                item = content_type.get_object_for_this_type(pk=object_id)
            lesson = module.lessons.create(
                title=getattr(item, "title", "Lección"),
                order=lesson_order,
                is_published=True,
            )
            kwargs["lesson"] = lesson
            kwargs["order"] = 0
        return super().create(**kwargs)


class LessonBlock(models.Model):
    lesson = models.ForeignKey(
        "courses.Lesson", on_delete=models.CASCADE, related_name="blocks"
    )
    order = OrderField(blank=True, null=True, for_fields=["lesson"])
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    item = GenericForeignKey("content_type", "object_id")
    objects = LessonBlockManager()

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["lesson", "order"], name="unique_lessonblock_lesson_order"
            )
        ]

    def __str__(self):
        return f"{self.lesson.title} - {getattr(self.item, 'title', self.object_id)}"

    @property
    def course(self):
        return self.lesson.module.course

    @property
    def module(self):
        """Compatibilidad de lectura para URLs históricas basadas en contenido."""
        return self.lesson.module

    def get_absolute_url(self):
        return reverse(
            "courses:lesson_detail",
            kwargs={"slug": self.course.slug, "content_id": self.pk},
        )

    def get_preview_url(self):
        return reverse(
            "courses:lesson_preview",
            kwargs={"slug": self.course.slug, "content_id": self.pk},
        )

    def get_update_url(self):
        return reverse("courses:block_update", kwargs={"pk": self.pk})

    def get_delete_url(self):
        return reverse("courses:block_delete", kwargs={"pk": self.pk})

    def get_download_url(self):
        return reverse(
            "courses:block_download",
            kwargs={"lesson_id": self.lesson_id, "block_id": self.pk},
        )

    def get_video_url(self):
        return reverse("courses:video_stream", kwargs={"block_id": self.pk})
