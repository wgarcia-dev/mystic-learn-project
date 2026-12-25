from django.db import models
from django.urls import reverse

from apps.education.courses.fields import OrderField
from apps.education.courses.models.course import Course


class Module(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="modules")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    order = OrderField(blank=True, null=True, for_fields=["course"])

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return self.course.get_manage_url()

    def get_update_url(self):
        return reverse("courses:module_update", kwargs={"pk": self.pk})

    def get_delete_url(self):
        return reverse("courses:module_delete", kwargs={"pk": self.pk})

    def get_lesson_create_url(self):
        return reverse(
            "courses:lesson_create",
            kwargs={"slug": self.course.slug, "module_id": self.pk},
        )

    def get_content_reorder_url(self):
        return reverse("courses:content_reorder", kwargs={"module_id": self.pk})

    @property
    def contents(self):
        """QuerySet de compatibilidad para lectores históricos."""
        from apps.education.courses.models import LessonBlock

        return LessonBlock.objects.filter(lesson__module=self)
