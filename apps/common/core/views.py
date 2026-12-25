from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.generic import TemplateView

from apps.common.core.constants.features_info import FEATURES, PROJECT_FEATURE
from apps.common.core.constants.questions_info import FAQ_QUESTIONS
from apps.common.core.constants.team_info import TEAM
from apps.education.courses.models import Course


class IndexView(TemplateView):
    template_name = "core/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["features"] = FEATURES
        context["project_feature"] = PROJECT_FEATURE
        context["questions"] = FAQ_QUESTIONS
        context["team"] = TEAM
        context["public_courses"] = (
            Course.objects.filter(is_active=True).select_related("owner")
            .order_by("-created_at", "-pk")[:6]
        )

        return context

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            if request.user.is_admin_user:
                return redirect("management:admin_dashboard")
            return redirect("courses:course_list")

        return super().dispatch(request, *args, **kwargs)


def _error_navigation(request):
    if not request.user.is_authenticated:
        return {
            "primary_url": reverse("custom_auth:login"),
            "primary_label": "Iniciar sesión",
            "secondary_url": reverse("core:index"),
            "secondary_label": "Ir al inicio",
        }

    if request.path.startswith("/management/") and request.user.is_admin_user:
        return {
            "primary_url": reverse("management:admin_dashboard"),
            "primary_label": "Panel admin",
            "secondary_url": reverse("courses:course_list"),
            "secondary_label": "Ver catálogo",
        }

    return {
        "primary_url": reverse("courses:course_list"),
        "primary_label": "Ir al catálogo",
        "secondary_url": reverse("custom_auth:profile_edit"),
        "secondary_label": "Mi perfil",
    }


def error_403(request, exception=None):
    context = {
        **_error_navigation(request),
        "error_code": 403,
        "error_title": "Acceso bloqueado",
        "error_message": (
            "No tienes permisos para acceder a esta zona. "
            "Si tu sesión terminó, vuelve a iniciar sesión para continuar."
        ),
    }
    return render(request, "errors/generic.html", context, status=403)


def error_404(request, exception=None):
    context = {
        **_error_navigation(request),
        "error_code": 404,
        "error_title": "Ruta no encontrada",
        "error_message": "La página que buscas no existe o ya no está disponible.",
    }
    return render(request, "errors/generic.html", context, status=404)
