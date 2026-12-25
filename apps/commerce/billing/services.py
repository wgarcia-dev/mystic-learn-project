from datetime import timedelta
from uuid import uuid4

from django.contrib.contenttypes.models import ContentType
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import F, Q
from django.template.loader import render_to_string
from django.utils import timezone

from apps.commerce.billing.models import Invoice, InvoiceSequence
from apps.commerce.billing.pdf import build_invoice_pdf
from apps.commerce.payments.models import Payment
from apps.education.notifications.email_services import queue_email, send_outbound_email
from apps.education.notifications.models import OutboundEmail


def _safe_error(error: Exception) -> str:
    return f"{error.__class__.__name__}: operation failed"[:1000]


def _next_invoice_number(year: int) -> str:
    sequence, _ = InvoiceSequence.objects.get_or_create(year=year)
    sequence = InvoiceSequence.objects.select_for_update().get(pk=sequence.pk)
    sequence.last_value = F("last_value") + 1
    sequence.save(update_fields=["last_value"])
    sequence.refresh_from_db(fields=["last_value"])
    return f"ML-{year}-{sequence.last_value:06d}"


def _get_or_create_snapshot(payment: Payment) -> Invoice:
    existing = Invoice.objects.filter(payment=payment).first()

    if existing:
        return existing
    now = timezone.now()

    return Invoice.objects.create(
        payment=payment,
        purchaser=payment.user,
        course=payment.course,
        number=_next_invoice_number(now.year),
        buyer_name=payment.user.get_full_name() or payment.user.username,
        buyer_email=payment.user.email,
        course_title=payment.course.title,
        course_reference=str(payment.course_id),
        payment_reference=payment.stripe_checkout_id
        or f"{payment.provider}:{payment.pk}",
        currency=payment.currency.upper(),
        subtotal=payment.amount,
        total=payment.amount,
    )


def _claim_invoice_generation(invoice_id: int) -> str | None:
    now = timezone.now()
    token = uuid4().hex
    stale_before = now - timedelta(minutes=5)
    claimed = (
        Invoice.objects.filter(pk=invoice_id)
        .filter(
            Q(generation_claim_token="")
            | Q(generation_claim_started_at__isnull=True)
            | Q(generation_claim_started_at__lt=stale_before)
        )
        .update(
            generation_claim_token=token,
            generation_claim_started_at=now,
            generation_attempts=F("generation_attempts") + 1,
            updated_at=now,
        )
    )

    return token if claimed == 1 else None


def issue_invoice(payment_id: int) -> Invoice:
    with transaction.atomic():
        payment = (
            Payment.objects.select_for_update()
            .select_related("user", "course")
            .get(pk=payment_id)
        )
        if payment.status != Payment.Status.COMPLETED:
            raise ValueError("Only completed payments can receive an invoice")
        invoice = _get_or_create_snapshot(payment)

    if (
        invoice.generation_status == Invoice.GenerationStatus.GENERATED
        and invoice.pdf
        and invoice.pdf.storage.exists(invoice.pdf.name)
    ):
        return invoice

    token = _claim_invoice_generation(invoice.pk)

    if token is None:
        invoice.refresh_from_db()
        return invoice

    invoice.refresh_from_db()
    now = timezone.now()

    try:
        content = build_invoice_pdf(invoice)
        filename = f"comprobante-{invoice.number}.pdf"
        invoice.pdf.save(filename, ContentFile(content), save=False)
        Invoice.objects.filter(pk=invoice.pk, generation_claim_token=token).update(
            pdf=invoice.pdf.name,
            generation_status=Invoice.GenerationStatus.GENERATED,
            generation_error="",
            generated_at=now,
            generation_claim_token="",
            generation_claim_started_at=None,
            updated_at=now,
        )
    except Exception as error:
        Invoice.objects.filter(pk=invoice.pk, generation_claim_token=token).update(
            generation_status=Invoice.GenerationStatus.FAILED,
            generation_error=_safe_error(error),
            generation_claim_token="",
            generation_claim_started_at=None,
            updated_at=now,
        )

    invoice.refresh_from_db()
    return invoice


def process_invoice_delivery(payment_id: int) -> Invoice | None:
    try:
        invoice = issue_invoice(payment_id)
    except (Payment.DoesNotExist, ValueError):
        return None

    if (
        invoice.generation_status != Invoice.GenerationStatus.GENERATED
        or not invoice.pdf
        or not invoice.pdf.storage.exists(invoice.pdf.name)
    ):
        return invoice

    content_type = ContentType.objects.get_for_model(Invoice)
    delivery = OutboundEmail.objects.filter(
        content_type=content_type,
        object_id=invoice.pk,
        template_key="invoice_issued",
    ).first()

    if delivery is None:
        context = {
            "buyer_name": invoice.buyer_name,
            "course_title": invoice.course_title,
            "invoice_number": invoice.number,
        }

        delivery = queue_email(
            recipient=invoice.buyer_email,
            template_key="invoice_issued",
            context=context,
            related_object=invoice,
            attachment_storage_name=invoice.pdf.name,
            attachment_name=f"comprobante-{invoice.number}.pdf",
            idempotency_key=f"invoice:{invoice.pk}:issued",
        )

        delivery.subject = render_to_string(
            "billing/emails/invoice_subject.txt", context
        ).strip()
        delivery.save(update_fields=["subject", "updated_at"])

    if delivery.status != OutboundEmail.Status.SENT:
        send_outbound_email(delivery.pk)

    with transaction.atomic():
        delivery = OutboundEmail.objects.select_for_update().get(pk=delivery.pk)
        invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
        status_map = {
            OutboundEmail.Status.SENT: Invoice.DeliveryStatus.SENT,
            OutboundEmail.Status.FAILED: Invoice.DeliveryStatus.FAILED,
            OutboundEmail.Status.PENDING: Invoice.DeliveryStatus.PENDING,
        }

        invoice.delivery_attempts = delivery.attempts
        invoice.delivery_status = status_map[delivery.status]

        invoice.delivery_error = (
            delivery.last_error
            if delivery.status == OutboundEmail.Status.FAILED
            else ""
        )

        invoice.delivered_at = (
            delivery.sent_at if delivery.status == OutboundEmail.Status.SENT else None
        )

        invoice.save(
            update_fields=[
                "delivery_attempts",
                "delivery_status",
                "delivery_error",
                "delivered_at",
                "updated_at",
            ]
        )

    return invoice
