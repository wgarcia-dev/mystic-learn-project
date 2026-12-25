"""Shared role and object permissions for course views and services."""


def is_admin(user):
    return bool(
        user.is_authenticated
        and user.is_active
        and (user.is_superuser or user.role == user.Role.ADMIN)
    )


def is_assigned_assistant(user, course):
    return bool(
        user.is_authenticated
        and user.is_active
        and user.role == user.Role.ASSISTANT
        and any(assistant.pk == user.pk for assistant in course.assistants.all())
    )


def can_manage_course_structure(user, course):
    return bool(
        is_admin(user)
        or (
            user.is_authenticated
            and user.is_active
            and user.role == user.Role.INSTRUCTOR
            and course.owner_id == user.pk
        )
    )


def can_act_as_course_staff(user, course):
    return can_manage_course_structure(user, course) or is_assigned_assistant(
        user, course
    )


def can_enroll_in_course(user):
    return bool(
        user.is_authenticated
        and user.is_active
        and not user.is_superuser
        and user.role == user.Role.STUDENT
    )
