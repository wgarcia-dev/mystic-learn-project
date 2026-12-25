from allauth.account.internal.flows import logout as logout_flow
from allauth.account.views import LogoutView
from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import (
    LoginView,
    PasswordChangeDoneView,
    PasswordChangeView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.contrib.sites.shortcuts import get_current_site
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import URLValidator
from django.db import transaction
from django.shortcuts import redirect
from django.template.loader import render_to_string
from django.urls import reverse_lazy
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views import View
from django.views.generic import CreateView, DetailView, FormView, TemplateView

from apps.common.custom_auth.forms import CustomUserCreationForm, ProfileUpdateForm
from apps.common.custom_auth.models.profile import UserProfile
from apps.common.custom_auth.tokens import email_verification_token

User = get_user_model()


class CustomLoginView(LoginView):
    template_name = "registration/login.html"
    redirect_authenticated_user = True

    def dispatch(self, request, *args, **kwargs):
        request.session.pop("suppress_next_login_message", None)
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        user = self.request.user
        if user.is_authenticated and user.is_admin_user:
            return reverse_lazy("management:admin_dashboard")
        return super().get_success_url()


class CustomLogoutView(LogoutView):
    http_method_names = ["post"]

    def logout(self):
        logout_flow.logout(self.request, show_message=False)
        self.request.session["suppress_next_login_message"] = True


def send_verification_email(request, user):
    """Construye y envía el correo de verificación de cuenta."""
    subject = render_to_string(
        "custom_auth/emails/verification_email_subject.txt",
        {"user": user},
    )
    subject = " ".join(subject.splitlines()).strip()

    context = {
        "user": user,
        "domain": request.get_host(),
        "protocol": "https" if request.is_secure() else "http",
        "uid": urlsafe_base64_encode(force_bytes(user.pk)),
        "token": email_verification_token.make_token(user),
    }

    send_mail(
        subject,
        render_to_string("custom_auth/emails/verification_email.txt", context),
        None,
        [user.email],
        html_message=render_to_string(
            "custom_auth/emails/verification_email.html", context
        ),
        fail_silently=False,
    )


class SignUpView(CreateView):
    form_class = CustomUserCreationForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("custom_auth:verification_sent")

    def form_valid(self, form):
        with transaction.atomic():
            response = super().form_valid(form)
            user = self.object
            user.is_active = False
            user.verification_pending = True
            user.save(update_fields=["is_active", "verification_pending"])

        try:
            send_verification_email(self.request, user)
        except Exception:
            messages.warning(
                self.request,
                "Tu cuenta se creó correctamente, pero no pudimos enviar el correo "
                "de verificación. Reinténtalo desde esta página.",
            )
            return redirect(self.success_url)

        messages.success(
            self.request,
            "¡Cuenta creada! Revisa tu bandeja de entrada para verificar tu correo "
            "y activar tu cuenta.",
        )
        return response

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(self.success_url)
        return super().dispatch(request, *args, **kwargs)


class VerificationSentView(TemplateView):
    template_name = "custom_auth/emails/verification_sent.html"


class VerifyEmailView(View):
    def get(self, request, uidb64, token):
        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(pk=uid)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            user = None

        if (
            user is not None
            and user.verification_pending
            and email_verification_token.check_token(user, token)
        ):
            if not user.is_active:
                user.is_active = True
                user.verification_pending = False
                user.save(update_fields=["is_active", "verification_pending"])
            messages.success(
                request,
                "¡Correo verificado! Tu cuenta está activa y ya puedes iniciar sesión.",
            )
            return redirect("custom_auth:login")

        messages.error(
            request,
            "El enlace de verificación no es válido o ha expirado. Solicita uno nuevo.",
        )
        return redirect("custom_auth:verification_sent")


class ResendVerificationView(View):
    def post(self, request):
        email = request.POST.get("email", "").strip()
        user = User.objects.filter(
            email__iexact=email, is_active=False, verification_pending=True
        ).first()

        if user is None:
            messages.warning(
                request,
                "No encontramos una cuenta pendiente de verificación con ese correo.",
            )
        else:
            try:
                send_verification_email(request, user)
                messages.success(request, "Hemos reenviado el correo de verificación.")
            except Exception:
                messages.error(
                    request,
                    "No fue posible enviar el correo en este momento. Inténtalo más tarde.",
                )

        return redirect("custom_auth:verification_sent")


class ProfileUpdateView(LoginRequiredMixin, FormView):
    """Edición del perfil del jugador (avatar, bio, redes y datos personales)."""

    template_name = "custom_auth/profile/profile_edit.html"
    form_class = ProfileUpdateForm
    success_url = reverse_lazy("custom_auth:profile_edit")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        profile, _ = UserProfile.objects.get_or_create(user=self.request.user)
        kwargs["instance"] = profile
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.save(user=self.request.user)
        messages.success(self.request, "¡Perfil actualizado! NUEVO RECORD guardado.")
        return super().form_valid(form)


class ProfileDeleteView(LoginRequiredMixin, FormView):
    """Zona peligrosa: autodestrucción de la cuenta (Game Over / Self-Destruct)."""

    template_name = "custom_auth/profile/profile_delete.html"
    success_url = reverse_lazy("core:index")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and (
            request.user.role != request.user.Role.STUDENT or request.user.is_superuser
        ):
            messages.warning(
                request,
                "Solo los estudiantes pueden desactivar su cuenta desde el perfil.",
            )
            return redirect("custom_auth:profile_edit")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        password = form.cleaned_data.get("password")
        user = self.request.user

        if not user.check_password(password):
            messages.error(
                self.request, "Contraseña incorrecta. La autodestrucción falló."
            )
            return super().form_invalid(form)

        from django.contrib.auth import logout
        from django.db import transaction

        from apps.admin.management.services.users import (
            _queue_email_after_commit,
            _revoke_user_sessions,
        )

        with transaction.atomic():
            user.is_active = False
            user.save(update_fields=["is_active"])
            _revoke_user_sessions(user.pk)
            _queue_email_after_commit(
                recipient=user.email,
                template_key="account_deactivated",
                context={
                    "username": user.username,
                    "name": user.get_full_name() or user.username,
                },
                related_object=user,
            )
        logout(self.request)
        messages.info(self.request, "¡GAME OVER! Tu cuenta fue desactivada.")
        return super().form_valid(form)

    def get_form(self, form_class=None):
        form_class = form_class or self.get_form_class()
        return form_class(self.request.POST or None)

    def get_form_class(self):
        from django import forms

        class _PasswordForm(forms.Form):
            password = forms.CharField(
                widget=forms.PasswordInput(
                    attrs={"placeholder": "Escribe tu contraseña para confirmar"}
                )
            )

        return _PasswordForm


class CustomPasswordResetView(PasswordResetView):
    """Recuperación de contraseña (link por email) usando URLs con namespace."""

    template_name = "account/password_reset_form.html"
    email_template_name = "account/password_reset_email.txt"
    html_email_template_name = "account/password_reset_email.html"
    subject_template_name = "account/password_reset_subject.txt"
    success_url = reverse_lazy("custom_auth:password_reset_done")


    def form_valid(self, form):
        self.extra_email_context = {"domain": self.request.get_host()}
        return super().form_valid(form)


class CustomPasswordResetDoneView(PasswordResetDoneView):
    template_name = "account/password_reset_done.html"


class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = "account/password_reset_confirm.html"
    success_url = reverse_lazy("custom_auth:password_reset_complete")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["password_setup"] = bool(self.user and self.user.password_setup_pending)
        return context

    def form_valid(self, form):
        with transaction.atomic():
            response = super().form_valid(form)
            form.user.password_setup_pending = False
            form.user.save(update_fields=["password_setup_pending"])
        # Un enlace de recuperación puede pertenecer a otra persona distinta
        # de la sesión actual. La sesión termina únicamente después de enviar
        # correctamente una contraseña de forma explícita.
        from django.contrib.auth import logout

        logout(self.request)
        return response


class CustomPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = "account/password_reset_complete.html"


class CustomPasswordChangeView(LoginRequiredMixin, PasswordChangeView):
    """Cambio de contraseña desde el perfil (usuario ya autenticado)."""

    template_name = "account/password_change_form.html"
    success_url = reverse_lazy("custom_auth:password_change_done")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.has_usable_password():
            messages.warning(
                request,
                "Tu cuenta no tiene contraseña configurada. "
                "Establece una para poder usarla al iniciar sesión.",
            )
            return redirect("custom_auth:password_set")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        messages.success(
            self.request,
            "¡Contraseña actualizada! Las demás sesiones quedaron cerradas.",
        )
        return super().form_valid(form)


class CustomPasswordSetView(LoginRequiredMixin, FormView):
    """Establecer contraseña para cuentas sin password (p. ej. login social)."""

    template_name = "account/password_change_form.html"
    form_class = SetPasswordForm
    success_url = reverse_lazy("custom_auth:password_change_done")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.has_usable_password():
            return redirect("custom_auth:password_change")
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.save()
        update_session_auth_hash(self.request, form.user)
        messages.success(
            self.request,
            "¡Contraseña configurada! Ahora puedes iniciar sesión con ella.",
        )
        return super().form_valid(form)


class CustomPasswordChangeDoneView(LoginRequiredMixin, PasswordChangeDoneView):
    template_name = "account/password_change_done.html"


class InstructorProfileView(DetailView):
    """Vista pública del perfil de un instructor."""

    model = User
    slug_field = "username"
    slug_url_kwarg = "username"
    template_name = "custom_auth/profile/instructor_profile.html"
    context_object_name = "instructor"

    def get_queryset(self):
        return super().get_queryset().select_related("profile")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from django.db.models import Avg

        from apps.education.courses.models.course import Course
        from apps.education.enrollments.models.enrollment import Enrollment
        from apps.education.reviews.models.review import Review

        instructor = self.object

        # Datos del instructor
        context["courses_count"] = Course.objects.filter(owner=instructor).count()
        context["students_count"] = (
            Enrollment.objects.filter(course__owner=instructor)
            .values("user")
            .distinct()
            .count()
        )

        # Calificación y reseñas
        instructor_reviews = Review.objects.filter(
            course__owner=instructor,
            parent__isnull=True,
            rating__isnull=False,
        )
        context["reviews_count"] = instructor_reviews.count()
        context["avg_rating"] = instructor_reviews.aggregate(avg=Avg("rating"))["avg"]

        # Cursos del instructor (públicos)
        context["courses"] = Course.objects.filter(owner=instructor).order_by(
            "-created_at"
        )[:6]
        validate_url = URLValidator(schemes=["http", "https"])
        context["social_links"] = {}
        for key, value in (instructor.profile.social_links or {}).items():
            if key not in {"website", "linkedin", "github", "twitter"} or not value:
                continue
            try:
                validate_url(value)
            except ValidationError:
                continue
            context["social_links"][key] = value

        return context
