from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Avg
from django.urls import reverse
from django.utils.functional import cached_property
from django.utils.text import slugify

from apps.common.core.models import BaseModel
from apps.education.courses.models.category import Category

LEVEL_CHOICES = (
    ("beginner", "Principiante"),
    ("intermediate", "Intermedio"),
    ("advanced", "Avanzado"),
)


class Course(BaseModel):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="courses",
    )
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    overview = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    maintenance_reason = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0.00,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    level = models.CharField(max_length=20, choices=LEVEL_CHOICES, default="beginner")
    image = models.ImageField(upload_to="courses/covers/", blank=True, null=True)
    assistants = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="assisted_courses",
        blank=True,
    )
    categories = models.ManyToManyField(
        Category,
        through="CourseCategory",
        related_name="courses",
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gte=0),
                name="course_price_non_negative",
            )
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title) or "curso"
            self.slug = base
            counter = 1
            while self._slug_exists(self.slug):
                self.slug = f"{base}-{counter}"
                counter += 1
        super().save(*args, **kwargs)

    def _slug_exists(self, slug):
        queryset = Course.objects.filter(slug=slug)
        if self.pk:
            queryset = queryset.exclude(pk=self.pk)
        return queryset.exists()

    @cached_property
    def rating(self):
        average = getattr(self, "average_rating", None)
        if average is None:
            average = self.reviews.filter(
                parent__isnull=True, rating__isnull=False
            ).aggregate(value=Avg("rating"))["value"]
        return round(average or 0, 2)

    @property
    def is_free(self):
        return self.price == Decimal("0.00")

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("courses:course_detail", kwargs={"slug": self.slug})

    def get_manage_url(self):
        return reverse("courses:course_manage", kwargs={"slug": self.slug})

    def get_analytics_url(self):
        return reverse("courses:course_analytics", kwargs={"slug": self.slug})

    def get_update_url(self):
        return reverse("courses:course_update", kwargs={"slug": self.slug})

    def get_delete_url(self):
        return reverse("courses:course_delete", kwargs={"slug": self.slug})

    def get_admin_delete_url(self):
        return reverse("management:course_delete", kwargs={"slug": self.slug})

    def get_status_url(self):
        return reverse("courses:course_status", kwargs={"slug": self.slug})

    def get_checkout_url(self):
        return reverse("payments:checkout", kwargs={"slug": self.slug})

    def get_enroll_url(self):
        return reverse("enrollments:enroll", kwargs={"slug": self.slug})

    def get_reviews_create_url(self):
        return reverse("reviews:create", kwargs={"slug": self.slug})

    def get_module_create_url(self):
        return reverse("courses:module_create", kwargs={"slug": self.slug})

    def get_module_reorder_url(self):
        return reverse("courses:module_reorder", kwargs={"slug": self.slug})


class CourseCategory(models.Model):
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="course_categories"
    )
    category = models.ForeignKey(
        Category, on_delete=models.CASCADE, related_name="course_categories"
    )

    class Meta:
        unique_together = ("course", "category")

    def __str__(self):
        return f"{self.course.title} - {self.category.name}"
