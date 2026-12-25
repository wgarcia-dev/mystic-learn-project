import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import TemplateView

from apps.commerce.payments import services
from apps.commerce.payments.models import Payment
from apps.education.courses.models.course import Course
from apps.education.enrollments.models.enrollment import Enrollment
from apps.learning.progress.models.progress import CourseProgress


class CheckoutView(LoginRequiredMixin, View):
    # Inicia el pago ('insertar moneda'). Para cursos gratis inscribe directo.

    def post(self, request, slug):
        course = get_object_or_404(Course, slug=slug, is_active=True)
        from apps.education.courses.policies import can_enroll_in_course

        if not can_enroll_in_course(request.user):
            raise PermissionDenied("Solo los estudiantes pueden comprar cursos.")

        if Enrollment.objects.filter(user=request.user, course=course).exists():
            return redirect("courses:course_detail", slug=slug)

        if course.is_free:
            with transaction.atomic():
                Enrollment.objects.get_or_create(user=request.user, course=course)
                CourseProgress.objects.get_or_create(user=request.user, course=course)
            messages.success(
                request, f"Inscripción confirmada. Bienvenido a '{course.title}'."
            )
            return redirect("courses:course_detail", slug=slug)

        payment, session_url = services.create_checkout_session(
            request.user, course, request=request
        )

        if session_url:
            return redirect(session_url)

        if payment.status == Payment.Status.COMPLETED or payment.stripe_checkout_id:
            return redirect("payments:success", public_id=payment.public_id)

        if not settings.ALLOW_DEMO_PAYMENTS or settings.STRIPE_SECRET_KEY:
            messages.error(
                request,
                "No fue posible iniciar el pago. Inténtalo de nuevo en unos minutos.",
            )

            return redirect("courses:course_detail", slug=slug)

        return redirect("payments:checkout_confirm", public_id=payment.public_id)


class CheckoutConfirmView(LoginRequiredMixin, TemplateView):
    # Pantalla arcade 'INSERT COIN' para confirmar el pago (modo demo / reinicio).

    template_name = "payments/checkout_confirm.html"

    def get(self, request, *args, **kwargs):
        payment = get_object_or_404(
            Payment,
            public_id=kwargs.get("public_id") or kwargs.get("pk"),
            user=request.user,
        )

        if payment.stripe_checkout_id:
            return redirect("payments:success", public_id=payment.public_id)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        payment = get_object_or_404(
            Payment,
            public_id=self.kwargs.get("public_id") or self.kwargs.get("pk"),
            user=self.request.user,
        )

        if payment.status == Payment.Status.COMPLETED:
            raise Http404("Este pago ya fue procesado.")

        context["payment"] = payment
        return context


class PaymentConfirmView(LoginRequiredMixin, View):
    # Confirma el pago en modo demo: finaliza y habilita el acceso.

    def post(self, request, public_id=None, pk=None):
        if not settings.ALLOW_DEMO_PAYMENTS:
            raise PermissionDenied("La confirmación local de pagos está deshabilitada.")

        payment = get_object_or_404(
            Payment,
            user=request.user,
            status=Payment.Status.PENDING,
        )

        if public_id:
            payment = get_object_or_404(
                Payment,
                public_id=public_id,
                user=request.user,
                status=Payment.Status.PENDING,
            )
        elif pk:
            payment = get_object_or_404(
                Payment, pk=pk, user=request.user, status=Payment.Status.PENDING
            )

        if payment.stripe_checkout_id or settings.STRIPE_SECRET_KEY:
            raise PermissionDenied("Este pago debe confirmarse con Stripe.")

        services.finalize_payment(payment)
        messages.success(request, "Pago confirmado. Ya puedes acceder al curso.")
        return redirect("payments:success", public_id=payment.public_id)


class PaymentSuccessView(LoginRequiredMixin, TemplateView):
    # Pantalla de fin de crédito (éxito del pago).

    template_name = "payments/success.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        public_id = self.kwargs.get("public_id") or self.kwargs.get("pk")
        payment = get_object_or_404(
            Payment, public_id=public_id, user=self.request.user
        )

        services.reconcile_payment(payment)
        context["payment"] = payment
        context["course"] = payment.course

        return context


class PaymentStatusView(LoginRequiredMixin, View):
    def get(self, request, public_id=None, pk=None):
        payment = get_object_or_404(Payment, public_id=public_id, user=request.user)

        services.reconcile_payment(payment)
        response = JsonResponse({"status": payment.status})
        response["Cache-Control"] = "no-store"

        return response


@method_decorator(csrf_exempt, name="dispatch")
class StripeWebhookView(View):
    # Webhook de Stripe: procesa 'checkout.session.completed'.

    def post(self, request, *args, **kwargs):
        payload = request.body
        sig_header = request.META.get("HTTP_STRIPE_SIGNATURE")

        if settings.STRIPE_WEBHOOK_SECRET:
            if not sig_header:
                return HttpResponse(status=400)

            try:
                event = services.stripe_construct_event(payload, sig_header)
            except Exception:
                return HttpResponse(status=400)
        elif settings.ALLOW_UNSIGNED_STRIPE_WEBHOOKS:
            try:
                event = json.loads(payload)
            except json.JSONDecodeError:
                return HttpResponse(status=400)
        else:
            return HttpResponse(status=400)

        if event.get("type") in {
            "checkout.session.completed",
            "checkout.session.async_payment_succeeded",
        }:
            session = event.get("data", {}).get("object", {})
            services.process_checkout_session_completed(session)

        return HttpResponse(status=200)
