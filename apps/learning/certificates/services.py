import base64
from datetime import timedelta
from io import BytesIO
from uuid import uuid4

import qrcode
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import F, Q
from django.template.loader import get_template
from django.urls import reverse
from django.utils import timezone

from apps.education.notifications.email_services import queue_email, send_outbound_email
from apps.education.notifications.models import OutboundEmail
from apps.education.notifications.services import notify
from apps.learning.certificates.models import Certificate


def get_or_create_certificate(user, course):
    """Devuelve (o crea) el certificado del jugador para el curso superado."""
    certificate, created = Certificate.objects.get_or_create(user=user, course=course)
    return certificate, created


def is_course_completed(user, course):
    from apps.learning.progress.models.progress import CourseProgress

    progress = CourseProgress.objects.filter(user=user, course=course).first()
    return bool(progress and progress.percentage >= 100.0)


def ensure_certificate(user, course):
    """Genera el certificado solo si el curso está al 100%. Idempotente."""
    if not is_course_completed(user, course):
        return None
    certificate, _ = get_or_create_certificate(user, course)
    return certificate


def ensure_certificate_pdf(certificate):
    """Ensure PDF snapshot exists for a certificate; lazily generate if missing.

    Returns the certificate with PDF persisted. Only generates for records
    that have no PDF yet (legacy snapshots)."""
    if certificate.pdf:
        if certificate.pdf.storage.exists(certificate.pdf.name):
            if (
                certificate.pdf_generation_status
                != Certificate.PdfGenerationStatus.GENERATED
            ):
                Certificate.objects.filter(pk=certificate.pk).update(
                    pdf_generation_status=Certificate.PdfGenerationStatus.GENERATED,
                    pdf_generation_error="",
                )
                certificate.refresh_from_db()
            return certificate
        Certificate.objects.filter(pk=certificate.pk).update(
            pdf_generation_status=Certificate.PdfGenerationStatus.FAILED,
            pdf_generation_error="FileNotFoundError: issued PDF is missing",
        )
        raise FileNotFoundError("Issued certificate PDF is missing from storage")
    now = timezone.now()
    token = uuid4().hex
    stale_before = now - timedelta(minutes=5)
    claimed = (
        Certificate.objects.filter(pk=certificate.pk)
        .filter(
            Q(pdf_generation_claim_token="")
            | Q(pdf_generation_claim_started_at__isnull=True)
            | Q(pdf_generation_claim_started_at__lt=stale_before)
        )
        .update(
            pdf_generation_claim_token=token,
            pdf_generation_claim_started_at=now,
            pdf_generation_attempts=F("pdf_generation_attempts") + 1,
            updated_at=now,
        )
    )
    if claimed != 1:
        certificate.refresh_from_db()
        return certificate
    certificate.refresh_from_db()
    verification_url = build_verification_url(certificate)
    try:
        pdf_bytes = build_certificate_pdf(certificate, verification_url)
        filename = f"certificado-{certificate.code}.pdf"
        certificate.pdf.save(filename, ContentFile(pdf_bytes.read()), save=False)
        Certificate.objects.filter(
            pk=certificate.pk, pdf_generation_claim_token=token
        ).update(
            pdf=certificate.pdf.name,
            pdf_generation_status=Certificate.PdfGenerationStatus.GENERATED,
            pdf_generation_error="",
            pdf_generation_claim_token="",
            pdf_generation_claim_started_at=None,
            updated_at=timezone.now(),
        )
    except Exception as error:
        Certificate.objects.filter(
            pk=certificate.pk, pdf_generation_claim_token=token
        ).update(
            pdf_generation_status=Certificate.PdfGenerationStatus.FAILED,
            pdf_generation_error=f"{error.__class__.__name__}: PDF generation failed"[
                :1000
            ],
            pdf_generation_claim_token="",
            pdf_generation_claim_started_at=None,
            updated_at=timezone.now(),
        )
        raise
    certificate.refresh_from_db()
    return certificate


def build_verification_url(certificate):
    """URL pública que valida un certificado por su código QR único."""
    path = reverse("certificates:certificate_verify", args=[certificate.code])
    return f"{settings.PUBLIC_BASE_URL}{path}"


def qr_data_uri(url):
    """Devuelve el QR como data URI PNG para mostrarlo en la web (sin archivos)."""
    img = qrcode.make(url, box_size=8, border=2)
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def build_certificate_pdf(certificate, verification_url):
    from .design import render_certificate

    return render_certificate(certificate, verification_url)


def issue_certificate(user, course):
    """Emitir certificado con snapshot irreversible.

    Returns (certificate, created) where created is True if the certificate
    was just created, False if it already existed. External file and email I/O
    starts only after the database transaction commits."""
    existing = Certificate.objects.filter(user=user, course=course).first()
    if existing:
        return existing, False

    if not is_course_completed(user, course):
        return None, False

    certificate, created = get_or_create_certificate(user, course)

    if not created:
        return certificate, False

    transaction.on_commit(
        lambda certificate_id=certificate.pk: process_certificate_delivery(
            certificate_id
        ),
        robust=True,
    )

    return certificate, True


def process_certificate_delivery(certificate_id: int):
    """Generate the durable PDF and attempt its idempotent email delivery."""
    try:
        certificate = Certificate.objects.get(pk=certificate_id)
        ensure_certificate_pdf(certificate)
    except Exception:
        return None
    return queue_certificate_email(certificate_id)


def queue_certificate_email(certificate_id: int):
    """Encola un email de notificación de certificado completado.

    Returns the OutboundEmail instance, or None if email already sent
    or certificate has no PDF snapshot."""
    try:
        certificate = Certificate.objects.get(pk=certificate_id)
    except Certificate.DoesNotExist:
        return None

    if not certificate.user or not certificate.user.email:
        return None

    try:
        ensure_certificate_pdf(certificate)
    except Exception:
        return None
    if not certificate.pdf or not certificate.pdf.storage.exists(certificate.pdf.name):
        return None

    content_type = ContentType.objects.get_for_model(Certificate)
    existing = OutboundEmail.objects.filter(
        content_type=content_type,
        object_id=certificate.pk,
        template_key="certificate_completed",
    ).first()
    if existing:
        return existing

    # Generar asunto y cuerpo desde templates
    subject = (
        get_template("certificates/emails/completed_subject.txt")
        .render(
            {
                "student_name": certificate.student_name
                or certificate.user.get_full_name()
                or certificate.user.username,
                "course_title": certificate.course_title or certificate.course.title,
            }
        )
        .strip()
    )

    body = get_template("certificates/emails/completed_body.txt").render(
        {
            "student_name": certificate.student_name
            or certificate.user.get_full_name()
            or certificate.user.username,
            "course_title": certificate.course_title or certificate.course.title,
            "verify_url": build_verification_url(certificate),
        }
    )

    email = queue_email(
        recipient=certificate.user.email,
        template_key="certificate_completed",
        context={
            "student_name": certificate.student_name
            or certificate.user.get_full_name()
            or certificate.user.username,
            "course_title": certificate.course_title or certificate.course.title,
            "verify_url": build_verification_url(certificate),
            "body": body,
        },
        related_object=certificate,
        attachment_storage_name=certificate.pdf.name,
        attachment_name=f"certificado-{certificate.code}.pdf",
        idempotency_key=f"certificate:{certificate.pk}:completed",
    )
    email.subject = subject
    email.save(update_fields=["subject", "updated_at"])

    # Intentar enviar el email
    send_outbound_email(email.pk)

    return email


def send_certificate_email(certificate_id: int) -> OutboundEmail | None:
    """Alias para queue_certificate_email, para compatibilidad con otros módulos."""
    return queue_certificate_email(certificate_id)
