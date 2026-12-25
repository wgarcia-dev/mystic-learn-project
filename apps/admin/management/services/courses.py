from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import ProtectedError

from apps.education.courses.models.course import Course
from apps.education.courses.services.builder import delete_course as delete_course_graph

User = get_user_model()


def _is_admin(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and (user.role == User.Role.ADMIN or user.is_superuser)
    )


def delete_course(*, actor, course) -> None:
    if not _is_admin(actor):
        raise PermissionDenied(
            "Se requieren permisos de administrador para eliminar cursos."
        )

    with transaction.atomic():
        locked = (
            Course.objects.select_for_update()
            .select_related("owner")
            .filter(pk=course.pk)
            .first()
        )

        if locked is None:
            raise ValidationError("El curso solicitado no existe.")

        try:
            delete_course_graph(actor=actor, course=locked)
        except ProtectedError as error:
            raise ValidationError(
                "No se puede eliminar el curso porque hay elementos "
                "protegidos que dependen de él."
            ) from error
