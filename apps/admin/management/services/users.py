from collections import defaultdict
from dataclasses import dataclass
from functools import partial

from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.education.courses.models.course import Course
from apps.education.courses.services.builder import delete_owned_course_content
from apps.education.notifications.dispatcher import dispatch_email
from apps.education.notifications.email_services import queue_email
from apps.education.notifications.models import OutboundEmail

User = get_user_model()


@dataclass(frozen=True)
class RoleChange:
    user: User
    changed: bool
    email_queued: bool = False


def _require_admin(actor) -> None:
    if (
        not getattr(actor, "is_authenticated", False)
        or not actor.is_active
        or not actor.is_admin_user
    ):
        raise ValidationError("Se requieren permisos de administrador.")


def _valid_recipient(email: str) -> bool:
    if not email:
        return False

    try:
        validate_email(email)
    except ValidationError:
        return False
    return True


def _queue_email_after_commit(
    *,
    recipient: str,
    template_key: str,
    context: dict,
    related_object=None,
) -> OutboundEmail | None:
    if not _valid_recipient(recipient):
        return

    delivery = queue_email(
        recipient=recipient,
        template_key=template_key,
        context=context,
        related_object=related_object,
    )

    transaction.on_commit(
        partial(dispatch_email, delivery.pk),
        robust=True,
    )
    return delivery


def _lock_active_admins_and_actor(actor):
    active_admins = list(
        User.objects.select_for_update()
        .filter(is_active=True)
        .filter(Q(role=User.Role.ADMIN) | Q(is_superuser=True))
        .order_by("pk")
    )

    locked_actor = next(
        (candidate for candidate in active_admins if candidate.pk == actor.pk),
        None,
    )

    if locked_actor is None:
        locked_actor = User.objects.select_for_update().get(pk=actor.pk)

    _require_admin(locked_actor)
    return active_admins, locked_actor


def _lock_target(target, *, locked_admins):
    locked_target = next(
        (candidate for candidate in locked_admins if candidate.pk == target.pk),
        None,
    )

    return locked_target or User.objects.select_for_update().get(pk=target.pk)


def _guard_account_management(actor, target) -> None:
    if target.is_superuser:
        raise ValidationError(
            "Las cuentas de superadministrador no se modifican desde este panel."
        )

    if target.role == User.Role.ADMIN and not actor.is_superuser:
        raise ValidationError(
            "Solo un superadministrador puede gestionar cuentas de administradores."
        )


def _guard_admin_assignment(actor, role) -> None:
    if role == User.Role.ADMIN and not actor.is_superuser:
        raise ValidationError(
            "Solo un superadministrador puede conceder el rol de administrador."
        )


def _guard_active_admin_removal(target, *, locked_admins) -> None:
    if not (target.is_admin_user and target.is_active):
        return

    if len(locked_admins) <= 1:
        raise ValidationError("Debe permanecer al menos un administrador activo.")


def _revoke_user_sessions(user_id: int) -> None:
    session_keys = []

    for session in Session.objects.filter(expire_date__gte=timezone.now()).iterator():
        try:
            authenticated_user_id = session.get_decoded().get(SESSION_KEY)
        except Exception:
            continue

        if str(authenticated_user_id) == str(user_id):
            session_keys.append(session.session_key)

    if session_keys:
        Session.objects.filter(session_key__in=session_keys).delete()


def _detach_assistant(target) -> dict:
    if target.role != User.Role.ASSISTANT:
        return {}

    courses = list(
        Course.objects.select_for_update()
        .filter(assistants=target)
        .select_related("owner")
        .order_by("pk")
    )

    if courses:
        target.assisted_courses.remove(*courses)

    courses_by_instructor = defaultdict(list)

    for course in courses:
        courses_by_instructor[course.owner].append(course.title)

    return dict(courses_by_instructor)


def _notify_assistant_removal(
    *,
    assistant_name: str,
    courses_by_instructor: dict,
) -> None:
    for instructor, course_titles in courses_by_instructor.items():
        _queue_email_after_commit(
            recipient=instructor.email,
            template_key="assistant_removed",
            context={
                "assistant_name": assistant_name,
                "instructor_name": instructor.get_full_name() or instructor.username,
                "course_titles": course_titles,
            },
            related_object=instructor,
        )


def create_managed_user(*, actor, form, base_url="") -> User:
    if not form.is_valid():
        raise ValidationError("Los datos del usuario no son válidos.")

    with transaction.atomic():
        _, actor = _lock_active_admins_and_actor(actor)
        _guard_admin_assignment(actor, form.cleaned_data["role"])
        user = form.save()

        from django.conf import settings
        from django.contrib.auth.tokens import default_token_generator
        from django.urls import reverse
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode

        origin = base_url or getattr(
            settings,
            "PUBLIC_BASE_URL",
            "http://127.0.0.1:8000",
        )

        confirm_url = reverse(
            "custom_auth:password_reset_confirm",
            kwargs={
                "uidb64": urlsafe_base64_encode(force_bytes(user.pk)),
                "token": default_token_generator.make_token(user),
            },
        )

        link = origin.rstrip("/") + confirm_url

        _queue_email_after_commit(
            recipient=user.email,
            template_key="account_created",
            context={
                "name": user.get_full_name() or user.username,
                "username": user.username,
                "role": user.get_role_display(),
                "action_url": link,
                "has_initial_password": not user.password_setup_pending,
            },
            related_object=user,
        )

        return user


def change_user_role(*, actor, target, new_role: str) -> RoleChange:
    valid_roles = {value for value, _label in User.Role.choices}

    if new_role not in valid_roles:
        raise ValidationError("El rol seleccionado no es válido.")

    if actor.pk == target.pk and new_role != target.role:
        raise ValidationError("No puedes cambiar tu propio rol.")

    with transaction.atomic():
        locked_admins, actor = _lock_active_admins_and_actor(actor)
        locked_target = _lock_target(target, locked_admins=locked_admins)
        _guard_account_management(actor, locked_target)
        _guard_admin_assignment(actor, new_role)

        if locked_target.role == new_role:
            return RoleChange(locked_target, changed=False)

        if locked_target.courses.exists() and new_role not in {
            User.Role.INSTRUCTOR,
            User.Role.ADMIN,
        }:
            raise ValidationError(
                "Esta cuenta es responsable de cursos. Transfiere su titularidad "
                "antes de cambiarla a un rol sin gestión de cursos."
            )

        if locked_target.role == User.Role.ADMIN and new_role != User.Role.ADMIN:
            _guard_active_admin_removal(
                locked_target,
                locked_admins=locked_admins,
            )

        assistant_name = locked_target.get_full_name() or locked_target.username
        courses_by_instructor = (
            _detach_assistant(locked_target)
            if (
                locked_target.role == User.Role.ASSISTANT
                and new_role != User.Role.ASSISTANT
            )
            else {}
        )

        locked_target.role = new_role
        locked_target.save(update_fields=["role", "updated_at"])

        delivery = _queue_email_after_commit(
            recipient=locked_target.email,
            template_key="role_changed",
            context={
                "name": assistant_name,
                "username": locked_target.username,
                "role": locked_target.get_role_display(),
            },
            related_object=locked_target,
        )

        _notify_assistant_removal(
            assistant_name=assistant_name,
            courses_by_instructor=courses_by_instructor,
        )

        return RoleChange(locked_target, changed=True, email_queued=delivery is not None)


def set_user_active(*, actor, target, active: bool, reason="") -> User:
    if actor.pk == target.pk and not active:
        raise ValidationError("No puedes desactivar tu propia cuenta.")

    with transaction.atomic():
        locked_admins, actor = _lock_active_admins_and_actor(actor)
        locked_target = _lock_target(target, locked_admins=locked_admins)
        _guard_account_management(actor, locked_target)

        if locked_target.is_active == active:
            return locked_target

        if not active and not 10 <= len(reason.strip()) <= 1000:
            raise ValidationError(
                "Indica un motivo de entre 10 y 1000 caracteres para informar al usuario."
            )

        if not active:
            _guard_active_admin_removal(
                locked_target,
                locked_admins=locked_admins,
            )

        assistant_name = locked_target.get_full_name() or locked_target.username
        courses_by_instructor = _detach_assistant(locked_target) if not active else {}
        locked_target.is_active = active
        locked_target.verification_pending = False
        locked_target.save(
            update_fields=["is_active", "verification_pending", "updated_at"]
        )

        if not active:
            _revoke_user_sessions(locked_target.pk)
            _queue_email_after_commit(
                recipient=locked_target.email,
                template_key="account_deactivated",
                context={
                    "username": locked_target.username,
                    "name": assistant_name,
                    "reason": reason.strip(),
                },
                related_object=locked_target,
            )

            _notify_assistant_removal(
                assistant_name=assistant_name,
                courses_by_instructor=courses_by_instructor,
            )

        return locked_target


def delete_user_permanently(*, actor, target, reason="") -> None:
    if actor.pk == target.pk:
        raise ValidationError("No puedes eliminar tu propia cuenta.")

    with transaction.atomic():
        locked_admins, actor = _lock_active_admins_and_actor(actor)
        locked_target = _lock_target(target, locked_admins=locked_admins)

        _guard_account_management(actor, locked_target)
        _guard_active_admin_removal(locked_target, locked_admins=locked_admins)

        if not 10 <= len(reason.strip()) <= 1000:
            raise ValidationError(
                "Indica un motivo de entre 10 y 1000 caracteres para informar al usuario."
            )

        target_id = locked_target.pk
        username = locked_target.username
        target_name = locked_target.get_full_name() or username
        target_email = locked_target.email
        courses_by_instructor = _detach_assistant(locked_target)

        _revoke_user_sessions(target_id)
        delete_owned_course_content(actor=actor, owner=locked_target)

        locked_target.delete()

        _queue_email_after_commit(
            recipient=target_email,
            template_key="account_deleted",
            context={
                "username": username,
                "name": target_name,
                "reason": reason.strip(),
            },
        )

        _notify_assistant_removal(
            assistant_name=target_name,
            courses_by_instructor=courses_by_instructor,
        )
