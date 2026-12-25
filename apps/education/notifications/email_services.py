from datetime import timedelta
from pathlib import PurePosixPath
from time import sleep
from uuid import uuid4

from django.contrib.contenttypes.models import ContentType
from django.core.files.storage import default_storage
from django.core.mail import EmailMultiAlternatives, get_connection, send_mail
from django.db import OperationalError, connection, transaction
from django.db.models import F, Q
from django.template.loader import render_to_string
from django.utils import timezone

from apps.education.notifications.models import OutboundEmail

CLAIM_LEASE = timedelta(minutes=5)
SMTP_TIMEOUT_SECONDS = 30
CLAIM_LEASE_MARGIN = timedelta(seconds=30)
SQLITE_LOCK_RETRY_ATTEMPTS = 3

EMAIL_TEMPLATE_PATHS = {
    "course_notice": "courses/emails/course_notice.txt",
    "account_created": "management/emails/account_created.txt",
    "role_changed": "management/emails/role_changed.txt",
    "account_deactivated": "management/emails/account_deactivated.txt",
    "account_deleted": "management/emails/account_deleted.txt",
    "assistant_removed": "management/emails/assistant_removed.txt",
    "certificate_completed": "certificates/emails/completed_body.txt",
    "invoice_issued": "billing/emails/invoice_body.txt",
}


def retryable_delivery_ids(*, limit: int, now=None) -> list[int]:
    """Select failed or recoverable pending deliveries using the service lease."""
    if limit <= 0:
        return []
    now = now or timezone.now()
    stale_before = now - CLAIM_LEASE
    retryable_status = Q(
        status__in=(OutboundEmail.Status.FAILED, OutboundEmail.Status.PENDING)
    )
    reclaimable_lease = (
        Q(claim_token="")
        | Q(claim_started_at__isnull=True)
        | Q(claim_started_at__lt=stale_before)
    )
    return list(
        OutboundEmail.objects.filter(retryable_status, reclaimable_lease)
        .order_by("created_at", "pk")
        .values_list("pk", flat=True)[:limit]
    )


def queue_email(
    *,
    recipient: str,
    template_key: str,
    context: dict,
    related_object=None,
    attachment_storage_name: str = "",
    attachment_name: str = "",
    idempotency_key: str | None = None,
) -> OutboundEmail:
    """Persist a pending delivery without attempting network I/O."""
    normalized_storage_name = attachment_storage_name.replace("\\", "/")
    storage_path = PurePosixPath(normalized_storage_name)
    if normalized_storage_name and (
        normalized_storage_name.startswith("/")
        or ":" in storage_path.parts[0]
        or ".." in storage_path.parts
    ):
        raise ValueError("Attachment storage name must be relative")
    values = {
        "recipient": recipient,
        "subject": {
            "course_notice": "Actualización de tu curso en Mystic Learn",
            "account_created": "Bienvenido a Mystic Learn",
            "account_deleted": "Información sobre tu cuenta de Mystic Learn",
            "account_deactivated": "Tu cuenta de Mystic Learn ha sido desactivada",
            "role_changed": "Tu rol en Mystic Learn ha cambiado",
            "assistant_removed": "Actualización de tus cursos asignados",
        }.get(template_key, template_key),
        "context": context,
        "attachment_storage_name": normalized_storage_name,
        "attachment_name": PurePosixPath(attachment_name.replace("\\", "/")).name
        if attachment_name
        else "",
    }
    if related_object is not None:
        values["content_type"] = ContentType.objects.get_for_model(related_object)
        values["object_id"] = related_object.pk
    if not idempotency_key:
        return OutboundEmail.objects.create(template_key=template_key, **values)
    for attempt in range(SQLITE_LOCK_RETRY_ATTEMPTS):
        try:
            delivery, _ = OutboundEmail.objects.get_or_create(
                idempotency_key=idempotency_key,
                defaults={"template_key": template_key, **values},
            )
            return delivery
        except OperationalError as error:
            if (
                not _is_sqlite_lock_contention(error)
                or attempt + 1 == SQLITE_LOCK_RETRY_ATTEMPTS
            ):
                raise
            sleep(0.01 * (attempt + 1))


def _safe_error_summary(error: Exception) -> str:
    """Keep diagnostics useful without persisting SMTP or provider credentials."""
    return f"{error.__class__.__name__}: email delivery failed"[:1000]


def _render_delivery_body(delivery: OutboundEmail) -> str:
    """Render only registered delivery templates; unknown keys retain legacy empty text."""
    template_name = EMAIL_TEMPLATE_PATHS.get(delivery.template_key)
    if not template_name:
        return ""
    return render_to_string(template_name, delivery.context)


def _render_delivery_html(delivery, body):
    if delivery.template_key == "certificate_completed":
        return render_to_string(
            "certificates/emails/completed_body.html", delivery.context
        )
    if delivery.template_key in {
        "course_notice",
        "account_created",
        "account_deleted",
        "account_deactivated",
        "role_changed",
        "assistant_removed",
    }:
        return render_to_string(
            "management/emails/account_notice.html",
            {
                **delivery.context,
                "template_key": delivery.template_key,
                "message_body": body,
            },
        )
    return None


def _attachment_storage(delivery: OutboundEmail):
    related = delivery.related_object
    document = getattr(related, "pdf", None)
    if document and document.name == delivery.attachment_storage_name:
        return document.storage
    return default_storage


def validate_delivery_timing() -> None:
    """Reject a configuration that permits the SMTP call to outlive its claim."""
    if SMTP_TIMEOUT_SECONDS <= 0:
        raise ValueError("SMTP timeout must be positive")
    if CLAIM_LEASE <= timedelta(seconds=SMTP_TIMEOUT_SECONDS) + CLAIM_LEASE_MARGIN:
        raise ValueError(
            "Email claim lease must exceed SMTP timeout plus its safety margin"
        )


def _claim_once(delivery_id: int, token: str, now, stale_before) -> bool:
    """Make one atomic, backend-portable attempt to reserve a delivery."""
    with transaction.atomic():
        deliveries = OutboundEmail.objects
        if connection.features.has_select_for_update:
            try:
                delivery = deliveries.select_for_update().get(pk=delivery_id)
            except OutboundEmail.DoesNotExist:
                return False
            if delivery.status == OutboundEmail.Status.SENT:
                return False

        return bool(
            deliveries.filter(pk=delivery_id)
            .exclude(status=OutboundEmail.Status.SENT)
            .filter(
                Q(claim_token="")
                | Q(claim_started_at__isnull=True)
                | Q(claim_started_at__lt=stale_before)
            )
            .update(
                claim_token=token,
                claim_started_at=now,
                attempts=F("attempts") + 1,
                updated_at=now,
            )
        )


def _is_sqlite_lock_contention(error: OperationalError) -> bool:
    """Recognize only SQLite's documented database-lock contention errors."""
    message = str(error).lower()
    return connection.vendor == "sqlite" and (
        "database is locked" in message or "database table is locked" in message
    )


def _claim_delivery(delivery_id: int) -> str | None:
    """Atomically reserve a delivery before calling the email backend."""
    now = timezone.now()
    token = uuid4().hex
    stale_before = now - CLAIM_LEASE

    for attempt in range(SQLITE_LOCK_RETRY_ATTEMPTS):
        try:
            claimed = _claim_once(delivery_id, token, now, stale_before)
        except OperationalError as error:
            if not _is_sqlite_lock_contention(error):
                raise
            if attempt + 1 == SQLITE_LOCK_RETRY_ATTEMPTS:
                return None
            continue
        return token if claimed else None

    return None


def _release_failed_claim(delivery_id: int, token: str, error: Exception) -> bool:
    """Record a retryable failure only while this worker owns the claim."""
    updated = OutboundEmail.objects.filter(pk=delivery_id, claim_token=token).update(
        status=OutboundEmail.Status.FAILED,
        last_error=_safe_error_summary(error),
        claim_token="",
        claim_started_at=None,
        updated_at=timezone.now(),
    )
    return updated == 1


def _complete_claim(delivery_id: int, token: str) -> bool:
    """Mark the delivery sent only while this worker owns the claim."""
    now = timezone.now()
    updated = OutboundEmail.objects.filter(pk=delivery_id, claim_token=token).update(
        status=OutboundEmail.Status.SENT,
        last_error="",
        sent_at=now,
        claim_token="",
        claim_started_at=None,
        updated_at=now,
    )
    return updated == 1


def send_outbound_email(delivery_id: int) -> bool:
    """Send a delivery once after persistently claiming it across workers."""
    validate_delivery_timing()
    token = _claim_delivery(delivery_id)
    if token is None:
        return False

    delivery = OutboundEmail.objects.get(pk=delivery_id)
    try:
        body = _render_delivery_body(delivery)
        email_connection = get_connection(timeout=SMTP_TIMEOUT_SECONDS)
        if delivery.attachment_storage_name:
            with _attachment_storage(delivery).open(
                delivery.attachment_storage_name, "rb"
            ) as attachment:
                attachment_bytes = attachment.read()
            message = EmailMultiAlternatives(
                subject=delivery.subject,
                body=body,
                to=[delivery.recipient],
                connection=email_connection,
            )
            html = _render_delivery_html(delivery, body)
            if html:
                message.attach_alternative(html, "text/html")
            message.attach(
                delivery.attachment_name or "documento.pdf",
                attachment_bytes,
                "application/pdf",
            )
            sent_count = message.send(fail_silently=False)
        else:
            sent_count = send_mail(
                delivery.subject,
                body,
                None,
                [delivery.recipient],
                fail_silently=False,
                connection=email_connection,
                html_message=_render_delivery_html(delivery, body),
            )
        if sent_count != 1:
            raise RuntimeError("Email backend did not accept the delivery")
    except Exception as error:
        _release_failed_claim(delivery_id, token, error)
        return False

    return _complete_claim(delivery_id, token)
