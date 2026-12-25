import os

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.views import View

from apps.education.courses.models import File, LessonBlock, Question, Quiz
from apps.education.courses.policies import can_act_as_course_staff, can_enroll_in_course
from apps.education.enrollments.models import Enrollment


def _authorize_block_access(request, block):
    course = block.course
    is_course_staff = can_act_as_course_staff(request.user, course)
    is_enrolled_student = (
        can_enroll_in_course(request.user)
        and course.is_active
        and block.lesson.is_published
        and Enrollment.objects.filter(user=request.user, course=course).exists()
    )
    allowed = is_course_staff or is_enrolled_student
    if not allowed:
        raise PermissionDenied("Debes estar inscrito para descargar este archivo.")


class BlockFileDownloadView(LoginRequiredMixin, View):
    def get(self, request, lesson_id, block_id):
        block = get_object_or_404(
            LessonBlock.objects.select_related(
                "lesson__module__course", "content_type"
            ),
            pk=block_id,
            lesson_id=lesson_id,
        )
        _authorize_block_access(request, block)
        item = block.item
        if not isinstance(item, File) or not item.file:
            raise Http404("Archivo no encontrado.")
        safe_name = os.path.basename(item.file.name)
        return FileResponse(
            item.file.open("rb"), as_attachment=True, filename=safe_name
        )


class QuestionAttachmentDownloadView(LoginRequiredMixin, View):
    def get(self, request, block_id, question_id):
        block = get_object_or_404(
            LessonBlock.objects.select_related(
                "lesson__module__course", "content_type"
            ),
            pk=block_id,
        )
        if not isinstance(block.item, Quiz):
            raise Http404("Quiz no encontrado.")
        _authorize_block_access(request, block)
        question = get_object_or_404(
            Question.objects.select_related("quiz"),
            pk=question_id,
            quiz_id=block.object_id,
        )
        if not question.attachment:
            raise Http404("Archivo no encontrado.")
        safe_name = os.path.basename(question.attachment.name)
        return FileResponse(
            question.attachment.open("rb"),
            as_attachment=True,
            filename=safe_name,
        )
