from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied

from apps.education.courses.policies import (
    can_act_as_course_staff,
    can_enroll_in_course,
    can_manage_course_structure,
    is_admin,
)
from apps.education.enrollments.models.enrollment import Enrollment


class StudentRequiredMixin(UserPassesTestMixin):
    """Garantiza que el usuario esté autenticado."""

    def test_func(self):
        return self.request.user.is_authenticated


class EnrolledStudentRequiredMixin(UserPassesTestMixin):
    """Garantiza que el estudiante esté formalmente inscrito en el curso antes de ver las lecciones."""

    def test_func(self):
        user = self.request.user
        if not user.is_authenticated:
            return False

        course = getattr(self, "course", None) or self.get_object()

        return (
            can_enroll_in_course(user)
            and course.is_active
            and Enrollment.objects.filter(user=user, course=course).exists()
        )

    def handle_no_permission(self):
        raise PermissionDenied(
            "Debes ser estudiante e inscribirte en este curso para ver sus lecciones."
        )


class InstructorRequiredMixin(UserPassesTestMixin):
    """Garantiza que solo instructores, administradores o superusuarios accedan."""

    def test_func(self):
        user = self.request.user
        return user.is_authenticated and user.is_active and user.is_instructor_user

    def handle_no_permission(self):
        raise PermissionDenied(
            "Necesitas permisos de instructor para acceder a esta sección."
        )


class CourseOwnerRequiredMixin(UserPassesTestMixin):
    """Autoriza a administradores y al instructor propietario del curso."""

    def test_func(self):
        user = self.request.user
        if not (user.is_authenticated and user.is_active and user.is_instructor_user):
            return False
        obj = self.get_object()
        course = obj if hasattr(obj, "owner") else getattr(obj, "course", None)
        return bool(course and can_manage_course_structure(user, course))

    def handle_no_permission(self):
        raise PermissionDenied(
            "No tienes autorización para modificar un curso que no te pertenece."
        )


class CourseOwnerOrAssistantRequiredMixin(UserPassesTestMixin):
    """Autoriza preview y comunidad, nunca mutaciones de estructura."""

    def test_func(self):
        obj = self.get_object()
        course = obj if hasattr(obj, "owner") else getattr(obj, "course", None)
        return bool(course and can_act_as_course_staff(self.request.user, course))

    def handle_no_permission(self):
        raise PermissionDenied(
            "Necesitas administrar el curso o ser un ayudante asignado."
        )


class AdminRequiredMixin(UserPassesTestMixin):
    """Garantiza que solo administradores y superusuarios accedan."""

    def test_func(self):
        return is_admin(self.request.user)

    def handle_no_permission(self):
        raise PermissionDenied(
            "Necesitas permisos de administrador para acceder a esta sección."
        )
