# Exportaciones de compatibilidad: la política de acceso pertenece a cursos.
from apps.education.courses.policies import (
    can_act_as_course_staff,
    can_enroll_in_course,
    can_manage_course_structure,
    is_admin,
    is_assigned_assistant,
)


def can_participate_in_course_discussion(user, course) -> bool:
    if not user.is_authenticated:
        return False
    if can_act_as_course_staff(user, course):
        return True
    if user.role != user.Role.STUDENT:
        return False

    from apps.education.enrollments.models import Enrollment

    return Enrollment.objects.filter(user=user, course=course).exists()


def can_delete_comment(
    user, review, *, course=None, assigned_assistant: bool | None = None
) -> bool:
    """Apply object-level moderation boundaries for every rendered/API action."""
    if not user.is_authenticated:
        return False
    course = course or review.course
    if is_admin(user) or review.user_id == user.pk or course.owner_id == user.pk:
        return True
    if assigned_assistant is None:
        assigned_assistant = is_assigned_assistant(user, course)
    return bool(assigned_assistant and review.user.role == review.user.Role.STUDENT)
