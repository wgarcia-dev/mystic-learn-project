import hashlib
import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone

from apps.common.core.models import BaseModel
from apps.common.core.storages import PrivateMediaStorage
from apps.education.courses.models.course import Course


def generate_certificate_code():
    """Código único de validación del trofeo, p. ej. 'ML-1A2B-3C4D-5E6F'."""
    raw = secrets.token_hex(8).upper()
    return "ML-" + "-".join(raw[i : i + 4] for i in range(0, 16, 4))


def pdf_hash(file_path):
    """Compute SHA-256 hash of a PDF file for snapshot integrity."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


private_media_storage = PrivateMediaStorage()


class Certificate(BaseModel):
    _IMMUTABLE_SNAPSHOT_FIELDS = (
        "user_id",
        "course_id",
        "code",
        "student_name",
        "student_username",
        "course_title",
        "issued_at",
        "document_version",
        "pdf",
    )

    class PdfGenerationStatus(models.TextChoices):
        PENDING = "pending", "Pendiente"
        GENERATED = "generated", "Generado"
        FAILED = "failed", "Fallido"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="certificates",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="certificates",
    )
    code = models.CharField(max_length=32, unique=True, blank=True)
    student_name = models.CharField(max_length=255, blank=True)
    student_username = models.CharField(max_length=150, blank=True)
    course_title = models.CharField(max_length=500, blank=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    document_version = models.CharField(max_length=64, default="1.0")
    snapshot_backfilled_fields = models.JSONField(default=list, editable=False)
    pdf = models.FileField(
        upload_to="certificates/pdfs/",
        blank=True,
        null=True,
        verbose_name="PDF snapshot",
        storage=private_media_storage,
    )
    pdf_generation_status = models.CharField(
        max_length=10,
        choices=PdfGenerationStatus.choices,
        default=PdfGenerationStatus.PENDING,
    )
    pdf_generation_attempts = models.PositiveIntegerField(default=0)
    pdf_generation_error = models.TextField(blank=True)
    pdf_generation_claim_token = models.CharField(max_length=32, blank=True)
    pdf_generation_claim_started_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "course"],
                condition=models.Q(user__isnull=False) & models.Q(course__isnull=False),
                name="unique_user_course_certificate",
            )
        ]
        ordering = ["-issued_at"]

    def save(self, *args, **kwargs):
        if self.pk:
            original = (
                type(self)
                .objects.filter(pk=self.pk)
                .values(*self._IMMUTABLE_SNAPSHOT_FIELDS)
                .first()
            )
            if original and any(
                original[field] != getattr(self, field)
                for field in self._IMMUTABLE_SNAPSHOT_FIELDS
            ):
                raise ValidationError(
                    "Los datos emitidos del certificado son inmutables."
                )
        if not self.code:
            self.code = generate_certificate_code()
        if not self.student_name and self.user:
            self.student_name = self.user.get_full_name() or self.user.username
        if not self.student_username and self.user:
            self.student_username = self.user.username
        if not self.course_title and self.course:
            self.course_title = self.course.title
        if not self.issued_at:
            self.issued_at = timezone.now()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student_username} - {self.course_title} ({self.code})"

    def get_absolute_url(self):
        return reverse("certificates:certificate_detail", kwargs={"code": self.code})

    def get_download_url(self):
        return reverse("certificates:certificate_download", kwargs={"code": self.code})

    def get_verify_url(self):
        return reverse("certificates:certificate_verify", kwargs={"code": self.code})
