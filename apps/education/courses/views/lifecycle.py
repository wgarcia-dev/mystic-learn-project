from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views import View

from apps.education.courses.models import Course
from apps.education.courses.services.lifecycle import set_course_active

from ._shared import CourseOwnerViewMixin


class CourseStatusView(CourseOwnerViewMixin, View):
    def get_object(self):
        return get_object_or_404(Course, slug=self.kwargs["slug"])

    def post(self, request, slug):
        value = request.POST.get("active")
        if value not in {"true", "false"}:
            return JsonResponse(
                {"success": False, "message": "Estado inválido."}, status=400
            )
        try:
            course = set_course_active(
                actor=request.user,
                course=self.get_object(),
                active=value == "true",
                reason=request.POST.get("reason", ""),
            )
        except ValidationError as error:
            return JsonResponse(
                {"success": False, "message": error.messages[0]}, status=400
            )
        return JsonResponse(
            {
                "success": True,
                "active": course.is_active,
                "message": "Curso reactivado."
                if course.is_active
                else "Curso pausado. Se notificará a los estudiantes.",
            }
        )
