from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.vary import vary_on_headers
from django.views.generic import TemplateView

from apps.admin.management.forms import AdminUserCreationForm, CategoryForm
from apps.admin.management.selectors.dashboard import (
    get_admin_dashboard_metrics,
    get_admin_users,
    get_dashboard_metrics,
    get_dashboard_series,
)
from apps.common.core.http import json_error, json_success
from apps.common.core.mixins import AdminRequiredMixin
from apps.education.courses.models.category import Category
from apps.education.courses.models.course import Course


class DashboardStateView(LoginRequiredMixin, AdminRequiredMixin, View):
    def get(self, request):
        response = json_success(
            message="Panel actualizado.",
            data={
                "metrics": get_dashboard_metrics(),
                "series": get_dashboard_series(),
                "learning_metrics": get_admin_dashboard_metrics(),
            },
        )

        response["Cache-Control"] = "no-store"
        return response


class AdminDashboardView(LoginRequiredMixin, AdminRequiredMixin, TemplateView):
    template_name = "management/admin_dashboard.html"
    panels = {
        "users": "management/partials/user_table.html",
        "courses": "management/partials/course_list.html",
        "categories": "management/partials/category_list.html",
    }

    @method_decorator(vary_on_headers("X-Dashboard-Panel"))
    def get(self, request, *args, **kwargs):
        panel = request.headers.get("X-Dashboard-Panel")
        if panel in self.panels:
            response = render(request, self.panels[panel], self.get_panel_context(panel))
            response["Cache-Control"] = "no-store"
            return response
        return super().get(request, *args, **kwargs)

    def get_panel_context(self, panel):
        params = self.request.GET
        if panel == "users":
            search = params.get("user_q", "").strip()[:100]
            active = Paginator(get_admin_users(True, search), 15).get_page(
                params.get("active_page")
            )
            inactive = Paginator(get_admin_users(False, search), 15).get_page(
                params.get("inactive_page")
            )
            return {"user_search": search, "active_page": active, "inactive_page": inactive}

        if panel == "categories":
            search = params.get("category_q", "").strip()[:100]
            categories = Category.objects.filter(name__icontains=search).order_by("name", "pk")
            page = Paginator(categories, 12).get_page(params.get("category_page"))
            return {"category_search": search, "category_page": page}

        search = params.get("course_q", "").strip()[:100]
        courses = (
            Course.objects.select_related("owner")
            .prefetch_related("categories", "assistants")
            .order_by("-created_at", "-pk")
        )
        if search:
            courses = courses.filter(
                Q(title__icontains=search)
                | Q(owner__username__icontains=search)
                | Q(owner__first_name__icontains=search)
                | Q(owner__last_name__icontains=search)
            )
        page = Paginator(courses, 10).get_page(params.get("course_page"))
        return {"course_search": search, "course_page": page}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        for panel in self.panels:
            context.update(self.get_panel_context(panel))
        dashboard_metrics = get_dashboard_metrics()

        context.update(
            {
                **dashboard_metrics,
                "dashboard_metrics": dashboard_metrics,
                "dashboard_series": get_dashboard_series(),
                "learning_metrics": get_admin_dashboard_metrics(),
                "user_form": AdminUserCreationForm(allow_admin=self.request.user.is_superuser),
                "category_form": CategoryForm(),
            }
        )

        return context

    def post(self, request, *args, **kwargs):
        return json_error(
            message="Las acciones administrativas usan endpoints dedicados.",
            errors={"action": ["Acción no reconocida en el panel administrativo."]},
        )
