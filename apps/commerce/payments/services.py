from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import stripe
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from apps.commerce.payments.models import Payment
from apps.education.enrollments.models.enrollment import Enrollment
from apps.learning.progress.models.progress import CourseProgress


def amount_in_cents(amount):
    # Convierte un importe decimal a céntimos (entero) para Stripe.
    return int(Decimal(str(amount)) * 100)


def _require_student_buyer(user):
    if not user.is_authenticated or user.role != user.Role.STUDENT:
        raise PermissionDenied("Solo los estudiantes pueden comprar cursos.")


def get_or_create_pending_payment(user, course):
    # Reutiliza un pago pendiente o crea uno nuevo (permite reintentos).

    _require_student_buyer(user)
    try:
        with transaction.atomic():
            payment, _ = Payment.objects.get_or_create(
                user=user,
                course=course,
                status=Payment.Status.PENDING,
                defaults={"amount": course.price},
            )
            return payment
    except IntegrityError:
        return Payment.objects.get(
            user=user, course=course, status=Payment.Status.PENDING
        )


def _session_value(session, key, default=None):
    if isinstance(session, dict):
        return session.get(key, default)
    return getattr(session, key, default)


def _claim_checkout_session(
    payment_id: int, *, renewal_source_id: str = ""
) -> tuple[str, str] | None:
    now = timezone.now()
    token = uuid4().hex

    claimed = (
        Payment.objects.filter(pk=payment_id)
        .filter(
            Q(stripe_session_claim_token="")
            | Q(stripe_session_claim_started_at__isnull=True)
            | Q(stripe_session_claim_started_at__lt=now - timedelta(minutes=5))
        )
        .update(
            stripe_session_claim_token=token,
            stripe_session_claim_started_at=now,
            updated_at=now,
        )
    )

    if claimed != 1:
        return None

    payment = Payment.objects.get(pk=payment_id)
    idempotency_key = payment.stripe_idempotency_key
    starts_new_renewal = (
        renewal_source_id
        and payment.stripe_idempotency_renewal_source_id != renewal_source_id
    )

    if starts_new_renewal or not idempotency_key:
        idempotency_key = f"ml-checkout-{payment_id}-{uuid4().hex}"

        Payment.objects.filter(pk=payment_id, stripe_session_claim_token=token).update(
            stripe_idempotency_key=idempotency_key,
            stripe_idempotency_renewal_source_id=renewal_source_id,
            updated_at=now,
        )

    return token, idempotency_key


def create_checkout_session(user, course, request=None):
    """
    Crea (o reutiliza) el Payment y, si hay clave de Stripe válida, genera una
    sesión de checkout. Devuelve (payment, session_url_or_None). Si no hay clave
    (o falla Stripe), `session_url` es None y el flujo cae al modo demo local.
    """
    payment = get_or_create_pending_payment(user, course)

    if not settings.STRIPE_SECRET_KEY:
        return payment, None

    stripe.api_key = settings.STRIPE_SECRET_KEY

    renewal_source_id = ""

    if payment.stripe_checkout_id:
        try:
            active_session = stripe.checkout.Session.retrieve(
                payment.stripe_checkout_id
            )
        except stripe.StripeError:
            return payment, None

        if _session_value(active_session, "status") == "open":
            return payment, _session_value(active_session, "url")

        if _session_value(active_session, "status") == "complete":
            reconcile_payment(payment)
            return payment, None

        if _session_value(active_session, "status") != "expired":
            return payment, None

        renewal_source_id = payment.stripe_checkout_id

    claim = _claim_checkout_session(payment.pk, renewal_source_id=renewal_source_id)

    if claim is None:
        payment.refresh_from_db()
        return payment, None

    claim_token, idempotency_key = claim

    success_path = reverse(
        "payments:success", kwargs={"public_id": str(payment.public_id)}
    )

    cancel_path = reverse("courses:course_detail", args=[course.slug])

    success_url = request.build_absolute_uri(success_path) if request else success_path
    cancel_url = request.build_absolute_uri(cancel_path) if request else cancel_path

    try:
        session = stripe.checkout.Session.create(
            idempotency_key=idempotency_key,
            payment_method_types=["card"],
            mode="payment",
            customer_email=user.email or None,
            line_items=[
                {
                    "price_data": {
                        "currency": payment.currency,
                        "unit_amount": amount_in_cents(payment.amount),
                        "product_data": {"name": course.title},
                    },
                    "quantity": 1,
                }
            ],
            success_url=success_url,
            cancel_url=cancel_url,
            metadata={
                "payment_id": str(payment.pk),
                "course_slug": course.slug,
            },
        )
    except stripe.StripeError:
        Payment.objects.filter(
            pk=payment.pk, stripe_session_claim_token=claim_token
        ).update(
            stripe_session_claim_token="",
            stripe_session_claim_started_at=None,
            updated_at=timezone.now(),
        )

        payment.refresh_from_db()
        return payment, None

    Payment.objects.filter(
        pk=payment.pk, stripe_session_claim_token=claim_token
    ).update(
        stripe_checkout_id=session.id,
        stripe_idempotency_renewal_source_id="",
        stripe_session_claim_token="",
        stripe_session_claim_started_at=None,
        updated_at=timezone.now(),
    )

    payment.refresh_from_db()
    return payment, session.url


def finalize_payment(payment):
    # Marca el pago como completado y garantiza inscripción + progreso.

    with transaction.atomic():
        locked = (
            Payment.objects.select_for_update()
            .select_related("user", "course")
            .get(pk=payment.pk)
        )
        if locked.status not in (Payment.Status.PENDING, Payment.Status.COMPLETED):
            raise ValueError(
                f"Payment cannot transition from {locked.status} to completed"
            )

        transitioned = locked.status != Payment.Status.COMPLETED

        if transitioned:
            locked.status = Payment.Status.COMPLETED
            locked.paid_at = timezone.now()
            locked.save(update_fields=["status", "paid_at", "updated_at"])

        Enrollment.objects.get_or_create(user=locked.user, course=locked.course)
        CourseProgress.objects.get_or_create(user=locked.user, course=locked.course)
        from apps.commerce.billing.services import process_invoice_delivery

        transaction.on_commit(
            lambda payment_id=locked.pk: process_invoice_delivery(payment_id),
            robust=True,
        )

    payment.status = locked.status
    payment.paid_at = locked.paid_at
    return locked


def process_checkout_session_completed(session):
    # Finaliza el pago a partir de una sesión de Stripe completada.

    if session.get("payment_status") != "paid":
        return False

    payment_id = (session.get("metadata") or {}).get("payment_id")
    payment = Payment.objects.filter(pk=payment_id).first()

    if (
        payment
        and payment.status in (Payment.Status.PENDING, Payment.Status.COMPLETED)
        and (
            not payment.stripe_checkout_id
            or payment.stripe_checkout_id == session.get("id")
        )
    ):
        finalize_payment(payment)
        return True

    return False


def stripe_construct_event(payload, sig_header):
    # Valida la firma del webhook y devuelve el evento Stripe.

    stripe.api_key = settings.STRIPE_SECRET_KEY
    event = stripe.Webhook.construct_event(
        payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
    )
    return event.to_dict()


def reconcile_payment(payment):
    # Resuelve un webhook retrasado mediante la sesión de Stripe guardada en el servidor.

    if (
        payment.status != Payment.Status.PENDING
        or not payment.stripe_checkout_id
        or not settings.STRIPE_SECRET_KEY
    ):
        return payment

    try:
        session = stripe.checkout.Session.retrieve(
            payment.stripe_checkout_id, api_key=settings.STRIPE_SECRET_KEY
        )
    except stripe.StripeError:
        return payment

    if (
        session.get("id") == payment.stripe_checkout_id
        and session.get("payment_status") == "paid"
        and str((session.get("metadata") or {}).get("payment_id")) == str(payment.pk)
        and session.get("amount_total") == amount_in_cents(payment.amount)
        and str(session.get("currency", "")).lower() == payment.currency.lower()
    ):
        finalize_payment(payment)

    payment.refresh_from_db()
    return payment
