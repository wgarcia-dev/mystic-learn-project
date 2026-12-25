import json

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.generic import View

from apps.education.courses.models import Lesson, LessonBlock, Quiz
from apps.education.courses.services.builder import (
    create_block,
    delete_block,
    reorder_blocks,
    track_stored_file_changes,
)

from ._shared import CourseOwnerViewMixin
from .builder import ITEM_MODELS, build_quiz_questions


def _quiz_questions_json(quiz, block=None):
    if not isinstance(quiz, Quiz):
        return ""
    questions = []
    for question in quiz.questions.prefetch_related("choices").order_by("order", "id"):
        choices = list(question.choices.all())
        questions.append(
            {
                "id": question.pk,
                "text": question.text,
                "choices": [choice.text for choice in choices],
                "correct": [
                    index for index, choice in enumerate(choices) if choice.is_correct
                ],
                "image": question.image.url if question.image else "",
                "video": reverse(
                    "courses:question_video_stream", args=[block.pk, question.pk]
                )
                if question.video and block
                else "",
                "attachment": question.attachment.name if question.attachment else "",
            }
        )
    return json.dumps(questions, ensure_ascii=False)


def _block_form(
    request, *, form, action_url, block_type, block=None, questions_json=None
):
    if questions_json is None:
        questions_json = _quiz_questions_json(block.item, block) if block else ""
    return render_to_string(
        "courses/builder/partials/block_form.html",
        {
            "form": form,
            "action_url": action_url,
            "block_type": block_type,
            "block": block,
            "questions_json": questions_json,
        },
        request=request,
    )


def _block_html(request, block):
    return render_to_string(
        "courses/builder/partials/block.html", {"block": block}, request=request
    )


class BlockCreateView(CourseOwnerViewMixin, View):
    """Create a concrete content item and attach it to a lesson."""

    def get_object(self):
        return get_object_or_404(Lesson, pk=self.kwargs["lesson_id"])

    def _block_type(self, lesson):
        block_type = self.kwargs["block_type"]
        if block_type not in ITEM_MODELS or lesson.course.slug != self.kwargs["slug"]:
            raise Http404("Invalid block type or course.")
        return block_type

    def get(self, request, lesson_id, **kwargs):
        lesson = self.get_object()
        block_type = self._block_type(lesson)
        _model, form_class = ITEM_MODELS[block_type]
        return render(
            request,
            "courses/builder/partials/block_form.html",
            {
                "form": form_class(),
                "action_url": request.path,
                "block_type": block_type,
                "questions_json": "",
            },
        )

    def post(self, request, lesson_id, **kwargs):
        lesson = self.get_object()
        block_type = self._block_type(lesson)
        _model, form_class = ITEM_MODELS[block_type]
        form = form_class(request.POST, request.FILES)
        try:
            with transaction.atomic():
                block = create_block(
                    actor=request.user,
                    lesson=lesson,
                    block_type=block_type,
                    form=form,
                )
                if isinstance(block.item, Quiz):
                    build_quiz_questions(
                        block.item,
                        request.POST.get("questions_json", ""),
                        files=request.FILES,
                    )
        except (ValueError, ValidationError) as error:
            if isinstance(error, ValidationError):
                form.add_error(None, error)
            return JsonResponse(
                {
                    "success": False,
                    "errors": form.errors,
                    "form_html": _block_form(
                        request,
                        form=form,
                        action_url=request.path,
                        block_type=block_type,
                        questions_json=request.POST.get("questions_json", ""),
                    ),
                },
                status=400,
            )
        return JsonResponse(
            {
                "success": True,
                "block_id": block.pk,
                "title": block.item.title,
                "block_type": block.content_type.model,
                "order": block.order,
                "html": _block_html(request, block),
            }
        )


class BlockUpdateView(CourseOwnerViewMixin, View):
    """Edit every field of a concrete block through its canonical form."""

    def get_object(self):
        return get_object_or_404(LessonBlock, pk=self.kwargs["pk"])

    def _form_class(self, block):
        try:
            return ITEM_MODELS[block.content_type.model][1]
        except KeyError as error:
            raise Http404("Invalid block type.") from error

    def _prepare_form(self, block, *args, **kwargs):
        form = self._form_class(block)(*args, **kwargs)
        if "file" in form.fields and getattr(block.item, "file", None):
            form.fields["file"].required = False
        return form

    def get(self, request, pk):
        block = self.get_object()
        return render(
            request,
            "courses/builder/partials/block_form.html",
            {
                "form": self._prepare_form(block, instance=block.item),
                "action_url": request.path,
                "block_type": block.content_type.model,
                "block": block,
                "questions_json": _quiz_questions_json(block.item, block),
            },
        )

    def post(self, request, pk):
        block = self.get_object()
        form = self._prepare_form(
            block, request.POST, request.FILES, instance=block.item
        )
        if not form.is_valid():
            return self._invalid_response(
                request,
                block,
                form,
                questions_json=request.POST.get("questions_json", ""),
            )
        try:
            with transaction.atomic():
                item = form.save(commit=False)
                item.owner = request.user
                with track_stored_file_changes(item):
                    item.save()
                if isinstance(item, Quiz):
                    existing_media = {
                        question.pk: {
                            "image": question.image or None,
                            "video": question.video or None,
                            "attachment": question.attachment or None,
                        }
                        for question in item.questions.order_by("order", "id")
                    }
                    build_quiz_questions(
                        item,
                        request.POST.get("questions_json", ""),
                        files=request.FILES,
                        existing_media=existing_media,
                    )
        except ValidationError as error:
            form.add_error(None, error)
            return self._invalid_response(
                request,
                block,
                form,
                questions_json=request.POST.get("questions_json", ""),
            )
        block.refresh_from_db()
        return JsonResponse(
            {
                "success": True,
                "block_id": block.pk,
                "title": block.item.title,
                "html": _block_html(request, block),
            }
        )

    def _invalid_response(self, request, block, form, questions_json=None):
        return JsonResponse(
            {
                "success": False,
                "errors": form.errors,
                "form_html": _block_form(
                    request,
                    form=form,
                    action_url=request.path,
                    block_type=block.content_type.model,
                    block=block,
                    questions_json=questions_json,
                ),
            },
            status=400,
        )


class BlockDeleteView(CourseOwnerViewMixin, View):
    """Delete a block and its unshared concrete object."""

    def get_object(self):
        return get_object_or_404(LessonBlock, pk=self.kwargs["pk"])

    def post(self, request, pk):
        block = self.get_object()
        lesson = block.lesson
        delete_block(actor=request.user, block=block)
        lesson.refresh_from_db(fields=["is_published"])
        is_empty = not lesson.blocks.exists()
        return JsonResponse(
            {
                "success": True,
                "is_empty": is_empty,
                "is_published": lesson.is_published,
                "publication_message": (
                    "Lección publicada."
                    if lesson.is_published
                    else "Lección guardada como borrador."
                ),
            }
        )


class BlockReorderView(CourseOwnerViewMixin, View):
    """Reorder all blocks within one lesson."""

    def get_object(self):
        return get_object_or_404(Lesson, pk=self.kwargs["lesson_id"])

    def post(self, request, lesson_id):
        lesson = self.get_object()
        try:
            payload = json.loads(request.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return JsonResponse(
                {"success": False, "message": "JSON inválido."}, status=400
            )
        if not isinstance(payload, dict) or not isinstance(payload.get("order"), list):
            return JsonResponse(
                {"success": False, "message": "Orden inválido."}, status=400
            )
        try:
            reorder_blocks(
                actor=request.user, lesson=lesson, ordered_ids=payload["order"]
            )
        except ValueError as error:
            return JsonResponse({"success": False, "message": str(error)}, status=400)
        return JsonResponse(
            {"success": True, "message": "Orden de bloques actualizado."}
        )


__all__ = (
    "BlockCreateView",
    "BlockUpdateView",
    "BlockDeleteView",
    "BlockReorderView",
)
