from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.template.loader import render_to_string
from django.views import View

from apps.admin.management.services.categories import (
    create_category,
    delete_category,
    rename_category,
)
from apps.common.core.http import json_error, json_success
from apps.common.core.mixins import AdminRequiredMixin
from apps.education.courses.models.category import Category


def _validation_error_response(error: ValidationError):
    return json_error(
        message=error.messages[0],
        errors={"__all__": error.messages},
    )


def _render_category_item(request, category) -> str:
    return render_to_string(
        "management/partials/category_item.html",
        {"category": category},
        request=request,
    )


class CategoryCreateView(LoginRequiredMixin, AdminRequiredMixin, View):
    http_method_names = ["post", "options"]

    def post(self, request, *args, **kwargs):
        try:
            category = create_category(name=request.POST.get("name", ""))
        except ValidationError as error:
            return _validation_error_response(error)
        return json_success(
            message=f"Categoría '{category.name}' creada correctamente.",
            data={
                "category_id": category.pk,
                "category_name": category.name,
                "html": _render_category_item(request, category),
            },
            status=201,
        )


class CategoryRenameView(LoginRequiredMixin, AdminRequiredMixin, View):
    http_method_names = ["post", "options"]

    def post(self, request, *args, **kwargs):
        category = Category.objects.filter(slug=self.kwargs["slug"]).first()
        if category is None:
            return json_error(
                message="Categoría no encontrada.",
                errors={"category": ["La categoría solicitada no existe."]},
                status=404,
            )

        try:
            renamed = rename_category(category, name=request.POST.get("name", ""))
        except ValidationError as error:
            return _validation_error_response(error)
        return json_success(
            message=f"Categoría renombrada a '{renamed.name}'.",
            data={
                "category_id": renamed.pk,
                "category_name": renamed.name,
                "html": _render_category_item(request, renamed),
            },
        )


class CategoryDeleteView(LoginRequiredMixin, AdminRequiredMixin, View):
    http_method_names = ["post", "options"]

    def post(self, request, *args, **kwargs):
        category = Category.objects.filter(slug=self.kwargs["slug"]).first()
        if category is None:
            return json_error(
                message="Categoría no encontrada.",
                errors={"category": ["La categoría solicitada no existe."]},
                status=404,
            )

        category_id = category.pk
        name = category.name
        delete_category(category)

        return json_success(
            message=f"Categoría '{name}' eliminada correctamente.",
            data={"category_id": category_id, "deleted": True},
        )
