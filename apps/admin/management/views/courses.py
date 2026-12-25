from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.views import View

from apps.admin.management.services.courses import delete_course
from apps.common.core.http import json_error, json_success
from apps.common.core.mixins import AdminRequiredMixin
from apps.education.courses.models.course import Course


class CourseDeleteView(LoginRequiredMixin, AdminRequiredMixin, View):
    http_method_names = ["post", "options"]

    def post(self, request, *args, **kwargs):
        course = Course.objects.filter(slug=self.kwargs["slug"]).first()
        if course is None:
            return json_error(
                message="Curso no encontrado.",
                errors={"course": ["El curso solicitado no existe."]},
                status=404,
            )

        title = course.title
        course_pk = course.pk

        try:
            delete_course(actor=request.user, course=course)
        except ValidationError as error:
            return json_error(
                message=error.messages[0],
                errors={"__all__": error.messages},
            )

        return json_success(
            message=f"Curso '{title}' eliminado correctamente.",
            data={"course_id": course_pk, "deleted": True},
        )
