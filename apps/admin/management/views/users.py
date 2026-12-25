from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.template.loader import render_to_string
from django.views import View

from apps.admin.management.forms import AdminUserCreationForm
from apps.admin.management.services.users import (
    change_user_role,
    create_managed_user,
    delete_user_permanently,
    set_user_active,
)
from apps.common.core.http import json_error, json_success
from apps.common.core.mixins import AdminRequiredMixin

User = get_user_model()


def _validation_error_response(error: ValidationError):
    return json_error(
        message=error.messages[0],
        errors={"__all__": error.messages},
    )


def _form_error_message(form) -> str:
    for field_name, errors in form.errors.as_data().items():
        if not errors:
            continue

        label = (
            "Formulario" if field_name == "__all__" else form.fields[field_name].label
        )
        return f"{label}: {errors[0].message}"

    return "No se pudo crear el usuario."


def _render_user_row(request, user) -> str:
    return render_to_string(
        "management/partials/user_row.html",
        {"managed_user": user},
        request=request,
    )


class AdminUserMutationView(LoginRequiredMixin, AdminRequiredMixin, View):
    http_method_names = ["post", "options"]

    def get_target(self):
        return User.objects.filter(username=self.kwargs["username"]).first()

    def target_not_found(self):
        return json_error(
            message="Usuario no encontrado.",
            errors={"user": ["El usuario solicitado no existe."]},
            status=404,
        )


class UserCreateView(AdminUserMutationView):
    def post(self, request, *args, **kwargs):
        form = AdminUserCreationForm(
            request.POST, allow_admin=request.user.is_superuser
        )

        if not form.is_valid():
            return json_error(
                message=_form_error_message(form),
                errors=form.errors.get_json_data(),
            )

        try:
            user = create_managed_user(
                actor=request.user,
                form=form,
                base_url=request.build_absolute_uri("/"),
            )
        except ValidationError as error:
            return _validation_error_response(error)

        return json_success(
            message=f"Usuario '{user.username}' creado correctamente.",
            data={
                "user_id": user.pk,
                "active": user.is_active,
                "role": user.role,
                "html": _render_user_row(request, user),
            },
            status=201,
        )


class UserRoleUpdateView(AdminUserMutationView):
    def post(self, request, *args, **kwargs):
        target = self.get_target()

        if target is None:
            return self.target_not_found()

        try:
            change = change_user_role(
                actor=request.user,
                target=target,
                new_role=request.POST.get("new_role", ""),
            )
        except ValidationError as error:
            return _validation_error_response(error)

        user = change.user
        if not change.changed:
            message = "El usuario ya tiene ese rol. No se realizaron cambios."
        elif change.email_queued:
            message = f"Rol de {user.username} actualizado. Aviso por correo en cola."
        else:
            message = f"Rol de {user.username} actualizado. La cuenta no tiene un correo válido."

        return json_success(
            message=message,
            data={
                "changed": change.changed,
                "email_queued": change.email_queued,
                "user_id": user.pk,
                "active": user.is_active,
                "role": user.role,
                "html": _render_user_row(request, user),
            },
        )


class UserStatusUpdateView(AdminUserMutationView):
    def post(self, request, *args, **kwargs):
        target = self.get_target()

        if target is None:
            return self.target_not_found()

        raw_active = request.POST.get("active", "").lower()

        if raw_active not in {"true", "false", "1", "0"}:
            return json_error(
                message="El estado solicitado no es válido.",
                errors={"active": ["Usa true o false."]},
            )

        try:
            user = set_user_active(
                actor=request.user,
                target=target,
                active=raw_active in {"true", "1"},
                reason=request.POST.get("reason", ""),
            )
        except ValidationError as error:
            return _validation_error_response(error)

        state = "activo" if user.is_active else "inactivo"

        return json_success(
            message=f"Usuario {user.username} marcado como {state}.",
            data={
                "user_id": user.pk,
                "active": user.is_active,
                "role": user.role,
                "html": _render_user_row(request, user),
            },
        )


class UserDeleteView(AdminUserMutationView):
    def post(self, request, *args, **kwargs):
        target = self.get_target()

        if target is None:
            return self.target_not_found()

        if request.POST.get("confirmation") != target.username:
            return json_error(
                message="Escribe el nombre de usuario exacto para confirmar.",
                errors={"confirmation": ["La confirmación no coincide."]},
            )

        target_id = target.pk
        username = target.username
        deleted_course_ids = list(target.courses.values_list("pk", flat=True))

        try:
            delete_user_permanently(
                actor=request.user,
                target=target,
                reason=request.POST.get("reason", ""),
            )
        except ValidationError as error:
            return _validation_error_response(error)

        return json_success(
            message=f"Usuario '{username}' eliminado permanentemente.",
            data={
                "user_id": target_id,
                "deleted": True,
                "deleted_course_ids": deleted_course_ids,
            },
        )
