from django.conf import settings
from django.db import models
from django.urls import reverse

from apps.common.core.models import BaseModel
from apps.common.core.storages import PrivateMediaStorage

private_media_storage = PrivateMediaStorage()


class InvoiceSequence(models.Model):
    year = models.PositiveSmallIntegerField(unique=True)
    last_value = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["year"]

    def __str__(self):
        return f"{self.year}: {self.last_value}"


class Invoice(BaseModel):
    class GenerationStatus(models.TextChoices):
        PENDING = "pending", "Pendiente"
        GENERATED = "generated", "Generado"
        FAILED = "failed", "Fallido"

    class DeliveryStatus(models.TextChoices):
        PENDING = "pending", "Pendiente"
        SENT = "sent", "Enviado"
        FAILED = "failed", "Fallido"

    payment = models.OneToOneField(
        "payments.Payment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoice",
    )

    purchaser = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoices",
    )

    course = models.ForeignKey(
        "courses.Course",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoices",
    )

    number = models.CharField(max_length=20, unique=True)
    buyer_name = models.CharField(max_length=255)
    buyer_email = models.EmailField()
    course_title = models.CharField(max_length=500)
    course_reference = models.CharField(max_length=64)
    payment_reference = models.CharField(max_length=255, blank=True)
    currency = models.CharField(max_length=3)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    total = models.DecimalField(max_digits=10, decimal_places=2)

    pdf = models.FileField(
        upload_to="billing/invoices/%Y/", blank=True, storage=private_media_storage
    )
    generation_status = models.CharField(
        max_length=10,
        choices=GenerationStatus.choices,
        default=GenerationStatus.PENDING,
    )

    generation_attempts = models.PositiveIntegerField(default=0)
    generation_error = models.TextField(blank=True)
    generated_at = models.DateTimeField(null=True, blank=True)
    generation_claim_token = models.CharField(max_length=32, blank=True)
    generation_claim_started_at = models.DateTimeField(null=True, blank=True)

    delivery_status = models.CharField(
        max_length=10,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.PENDING,
    )

    delivery_attempts = models.PositiveIntegerField(default=0)
    delivery_error = models.TextField(blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.number} — {self.buyer_name}"

    def get_absolute_url(self):
        return reverse("billing:invoice_detail", kwargs={"number": self.number})

    def get_download_url(self):
        return reverse("billing:invoice_download", kwargs={"number": self.number})
