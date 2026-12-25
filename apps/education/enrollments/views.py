from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import View

from apps.education.courses.models.course import Course
from apps.education.enrollments.models.enrollment import Enrollment
from apps.education.reviews.policies import can_enroll_in_course
from apps.learning.progress.models.progress import CourseProgress


class EnrollCourseView(LoginRequiredMixin, View):
    """Inscribe al estudiante en el curso ('insertar moneda') y lo prepara para jugar."""

    @transaction.atomic
    def post(self, request, slug):
        if not can_enroll_in_course(request.user):
            raise PermissionDenied("Solo los estudiantes pueden inscribirse.")
        course = get_object_or_404(Course, slug=slug, is_active=True)

        if course.is_free:
            _, created = Enrollment.objects.get_or_create(
                user=request.user, course=course
            )
            CourseProgress.objects.get_or_create(user=request.user, course=course)

            if created:
                messages.success(
                    request,
                    f"Moneda insertada. Te has inscrito en '{course.title}'.",
                )
            else:
                messages.info(
                    request,
                    f"Ya estabas inscrito en '{course.title}'. ¡A jugar!",
                )

            return redirect("courses:course_detail", slug=course.slug)

        messages.info(
            request,
            f"'{course.title}' es de pago. Usa el botón de compra en esta página.",
        )
        return redirect("courses:course_detail", slug=course.slug)
