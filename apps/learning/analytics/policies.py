"""Authorization rules for learning analytics."""

from django.core.exceptions import PermissionDenied

from apps.education.enrollments.models import Enrollment


def require_enrolled_student(user, lesson) -> None:
    """Allow analytics only for an enrolled student consuming this lesson."""
    if not user.is_authenticated or user.role != user.Role.STUDENT:
        raise PermissionDenied("Solo los estudiantes pueden registrar aprendizaje.")
    if not lesson or not lesson.module_id:
        raise PermissionDenied("La leccion no pertenece a un curso.")
    if not lesson.module.course.is_active:
        raise PermissionDenied("El curso está temporalmente en mantenimiento.")
    if not Enrollment.objects.filter(user=user, course=lesson.module.course).exists():
        raise PermissionDenied("Debes estar inscrito en este curso.")


def check_progress_range(progress_percent: float) -> bool:
    return 0 <= progress_percent <= 100
