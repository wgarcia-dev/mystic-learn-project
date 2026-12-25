from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.template.loader import render_to_string
from django.views.generic import View

from apps.common.core.http import json_error, json_success
from apps.education.courses.models.course import Course
from apps.education.enrollments.models.enrollment import Enrollment
from apps.education.reviews.forms import ReviewForm
from apps.education.reviews.models import Review
from apps.education.reviews.policies import (
    can_act_as_course_staff,
    can_delete_comment,
    can_participate_in_course_discussion,
    is_assigned_assistant,
)
from apps.education.reviews.selectors import get_comment_depth
from apps.education.reviews.services import (
    create_course_comment,
    delete_course_comment,
)


class ReviewCreateView(LoginRequiredMixin, View):
    """Create rated student reviews and unrated discussion nodes."""

    form_class = ReviewForm

    @staticmethod
    def _is_ajax(request):
        return request.headers.get("X-Requested-With") == "XMLHttpRequest"

    def _error(self, request, slug, message, status=400, errors=None):
        if self._is_ajax(request):
            return json_error(message=message, errors=errors, status=status)
        messages.error(request, message)
        return redirect("courses:course_detail", slug=slug)

    def _success(self, request, course, review, message, kind, created):
        if not self._is_ajax(request):
            messages.success(request, message)
            return redirect("courses:course_detail", slug=course.slug)

        review.thread_children = []
        review.can_delete = can_delete_comment(
            request.user,
            review,
            course=course,
            assigned_assistant=is_assigned_assistant(request.user, course),
        )
        rating_count = course.reviews.filter(
            parent__isnull=True, rating__isnull=False
        ).count()
        data = {
            "kind": kind,
            "created": created,
            "review_id": review.pk,
            "parent_id": review.parent_id,
            "html": render_to_string(
                "reviews/partials/comment_node.html",
                {
                    "course": course,
                    "comment": review,
                    "depth": get_comment_depth(course, review),
                    "can_reply_reviews": can_participate_in_course_discussion(
                        request.user, course
                    ),
                },
                request=request,
            ),
            "rating": float(course.rating),
            "rating_count": rating_count,
        }
        return json_success(message=message, data=data)

    def post(self, request, slug):
        course = get_object_or_404(
            Course.objects.prefetch_related("assistants"), slug=slug
        )
        parent_id = request.POST.get("parent_id")
        from apps.education.courses.models import Lesson

        lesson_id = request.POST.get("lesson_id")
        lesson = (
            get_object_or_404(
                Lesson.objects.filter(blocks__isnull=False).distinct(),
                pk=lesson_id,
                module__course=course,
                is_published=True,
            )
            if lesson_id
            else None
        )
        if lesson and not can_participate_in_course_discussion(request.user, course):
            return self._error(
                request, slug, "No tienes acceso a esta conversación.", 403
            )
        if (
            lesson
            and not course.is_active
            and not can_act_as_course_staff(request.user, course)
        ):
            return self._error(request, slug, "El curso está en mantenimiento.", 403)
        is_course_staff = can_act_as_course_staff(request.user, course)

        if parent_id:
            parent = get_object_or_404(
                Review, pk=parent_id, course=course, lesson=lesson
            )
            try:
                reply = create_course_comment(
                    actor=request.user,
                    course=course,
                    parent=parent,
                    lesson=lesson,
                    comment=request.POST.get("comment", ""),
                )
            except PermissionDenied as error:
                return self._error(request, slug, str(error), 403)
            except ValidationError as error:
                return self._error(request, slug, str(error.message), 400)
            return self._success(
                request, course, reply, "Respuesta publicada.", "reply", True
            )

        if is_course_staff or lesson:
            try:
                review = create_course_comment(
                    actor=request.user,
                    course=course,
                    lesson=lesson,
                    comment=request.POST.get("comment", ""),
                )
            except (PermissionDenied, ValidationError) as error:
                status = 403 if isinstance(error, PermissionDenied) else 400
                message = (
                    str(error.message)
                    if isinstance(error, ValidationError)
                    else str(error)
                )
                return self._error(request, slug, message, status)
            return self._success(
                request,
                course,
                review,
                "Comentario del equipo publicado.",
                "thread",
                True,
            )

        if (
            request.user.role != request.user.Role.STUDENT
            or not Enrollment.objects.filter(user=request.user, course=course).exists()
        ):
            return self._error(
                request, slug, "Debes estar inscrito para publicar una reseña.", 403
            )

        form = self.form_class(request.POST)
        if not form.is_valid():
            return self._error(
                request,
                slug,
                "Elige una puntuación de 1 a 5.",
                errors=form.errors.get_json_data(),
            )

        review, created = Review.objects.update_or_create(
            user=request.user,
            course=course,
            parent=None,
            lesson=None,
            defaults={
                "rating": form.cleaned_data["rating"],
                "comment": form.cleaned_data["comment"],
            },
        )
        message = "Reseña publicada." if created else "Reseña actualizada."
        return self._success(request, course, review, message, "thread", created)


class ReviewDeleteView(LoginRequiredMixin, View):
    """Delete one discussion node after object-level authorization."""

    def post(self, request, public_id=None, pk=None):
        if public_id:
            review = get_object_or_404(
                Review.objects.select_related(
                    "user", "course", "course__owner"
                ).prefetch_related("course__assistants"),
                public_id=public_id,
            )
        elif pk:
            review = get_object_or_404(
                Review.objects.select_related(
                    "user", "course", "course__owner"
                ).prefetch_related("course__assistants"),
                pk=pk,
            )
        else:
            raise Http404
        course = review.course
        try:
            delete_course_comment(actor=request.user, review=review)
        except PermissionDenied as error:
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return json_error(message=str(error), status=403)
            messages.error(request, "No tienes permiso para eliminar este comentario.")
            return redirect("courses:course_detail", slug=course.slug)

        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return json_success(
                message="Comentario eliminado.",
                data={"review_id": str(review.public_id)},
            )
        messages.success(request, "Comentario eliminado.")
        return redirect("courses:course_detail", slug=course.slug)
