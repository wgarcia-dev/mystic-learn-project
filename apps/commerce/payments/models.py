import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse

from apps.common.core.models import BaseModel
from apps.education.courses.models.course import Course


class Payment(BaseModel):
    public_id = models.UUIDField(
        default=uuid.uuid4, editable=False, unique=True, db_index=True
    )

    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        COMPLETED = "completed", "Completado"
        FAILED = "failed", "Fallido"
        REFUNDED = "refunded", "Reembolsado"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payments",
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="payments",
    )

    amount = models.DecimalField(max_digits=8, decimal_places=2)
    currency = models.CharField(max_length=3, default="EUR")
    provider = models.CharField(max_length=20, default="stripe")
    stripe_checkout_id = models.CharField(max_length=255, blank=True)
    stripe_idempotency_key = models.CharField(max_length=255, blank=True)
    stripe_idempotency_renewal_source_id = models.CharField(max_length=255, blank=True)
    stripe_session_claim_token = models.CharField(max_length=32, blank=True)
    stripe_session_claim_started_at = models.DateTimeField(null=True, blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "course"],
                condition=models.Q(status="pending"),
                name="unique_pending_payment_per_user_course",
            )
        ]

    def __str__(self):
        return (
            f"{self.user.username} - {self.course.title}: {self.amount} ({self.status})"
        )

    def get_status_url(self):
        return reverse("payments:status", kwargs={"public_id": str(self.public_id)})

    def get_absolute_url(self):
        return self.get_confirm_url()

    def get_confirm_url(self):
        return reverse(
            "payments:checkout_confirm", kwargs={"public_id": str(self.public_id)}
        )

    def get_pay_url(self):
        return reverse(
            "payments:confirm_pay", kwargs={"public_id": str(self.public_id)}
        )

    def get_success_url(self):
        return reverse("payments:success", kwargs={"public_id": str(self.public_id)})
