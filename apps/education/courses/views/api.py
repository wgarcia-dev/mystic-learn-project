import json

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.generic import View
from django.views.generic.edit import DeleteView

from apps.education.courses.forms.lesson import LessonForm
from apps.education.courses.models import Lesson, LessonBlock
from apps.education.courses.models.course import Course
from apps.education.courses.models.module import Module
from apps.education.courses.services.builder import (
    create_lesson,
    delete_block,
    delete_lesson,
    reorder_lessons,
    reorder_modules,
    set_lesson_publication,
    update_lesson,
)
from apps.education.reviews.policies import can_manage_course_structure

from ._shared import CourseOwnerViewMixin
from .blocks import BlockCreateView, BlockDeleteView, BlockReorderView, BlockUpdateView


class ContentDeleteView(CourseOwnerViewMixin, DeleteView):
    model = LessonBlock
    template_name = "courses/contents/content_confirm_delete.html"
    context_object_name = "content"

    def get_success_url(self):
        return reverse_lazy("courses:course_manage", args=[self.object.course.slug])

    def form_valid(self, form):
        messages.success(self.request, "Contenido eliminado del nivel.")
        success_url = self.get_success_url()
        delete_block(actor=self.request.user, block=self.object)
        return redirect(success_url)


# ---------------------------------------------------------------
# Reordenamiento de niveles y lecciones
# ---------------------------------------------------------------
def _swap_order(items, current_index, direction):
    """Intercambia el `order` de dos elementos consecutivos de una lista."""
    target_index = current_index - 1 if direction == "up" else current_index + 1
    if target_index < 0 or target_index >= len(items):
        return False

    current = items[current_index]
    target = items[target_index]
    current.order, target.order = target.order, current.order
    return True


class ModuleMoveView(CourseOwnerViewMixin, View):
    """Sube o baja un nivel dentro del curso."""

    def get_object(self):
        return get_object_or_404(Module, pk=self.kwargs["pk"])

    def post(self, request, *args, **kwargs):
        module = get_object_or_404(Module, pk=self.kwargs["pk"])
        modules = list(module.course.modules.order_by("order"))
        current_index = next(
            (i for i, m in enumerate(modules) if m.pk == module.pk), None
        )

        if current_index is None or not _swap_order(
            modules, current_index, self.kwargs["direction"]
        ):
            return redirect("courses:course_manage", slug=module.course.slug)

        Module.objects.bulk_update(modules, ["order"])
        messages.success(request, "Orden de niveles actualizado.")
        return redirect("courses:course_manage", slug=module.course.slug)


class ModuleReorderView(CourseOwnerViewMixin, View):
    """Acepta un POST JSON con el nuevo orden de módulos y actualiza sus campos `order`."""

    def get_object(self):
        return get_object_or_404(Course, slug=self.kwargs.get("slug"))

    def post(self, request, *args, **kwargs):
        import json

        course = get_object_or_404(Course, slug=kwargs.get("slug"))
        if not can_manage_course_structure(request.user, course):
            raise PermissionDenied("No tienes permiso para reordenar este curso.")

        try:
            payload = json.loads(request.body.decode("utf-8"))
            order = payload.get("order", [])
            offset = max(int(payload.get("offset", 0)), 0)
        except Exception:
            order = []
            offset = 0

        if not isinstance(order, list):
            return JsonResponse(
                {"success": False, "message": "Orden inválido."}, status=400
            )

        try:
            reorder_modules(
                actor=request.user,
                course=course,
                ordered_ids=order,
                offset=offset,
            )
        except ValueError as exc:
            return JsonResponse({"success": False, "message": str(exc)}, status=400)
        return JsonResponse(
            {"success": True, "message": "Orden de niveles actualizado."}
        )


class ContentMoveView(CourseOwnerViewMixin, View):
    """Sube o baja una lección dentro de su nivel."""

    def get_object(self):
        return get_object_or_404(LessonBlock, pk=self.kwargs["pk"])

    def post(self, request, *args, **kwargs):
        content = get_object_or_404(LessonBlock, pk=self.kwargs["pk"])
        contents = list(content.module.lessons.order_by("order"))
        current_index = next(
            (i for i, c in enumerate(contents) if c.pk == content.lesson_id), None
        )

        if current_index is None or not _swap_order(
            contents, current_index, self.kwargs["direction"]
        ):
            return redirect("courses:course_manage", slug=content.module.course.slug)

        reorder_lessons(
            actor=request.user,
            module=content.module,
            ordered_ids=[
                lesson.pk for lesson in sorted(contents, key=lambda item: item.order)
            ],
        )
        messages.success(request, "Orden de lecciones actualizado.")
        return redirect("courses:course_manage", slug=content.module.course.slug)


class ContentReorderView(CourseOwnerViewMixin, View):
    """Acepta POST JSON con nuevo orden de contenidos para un module_id dado."""

    def get_object(self):
        return get_object_or_404(Module, pk=self.kwargs.get("module_id"))

    def post(self, request, *args, **kwargs):
        module = get_object_or_404(Module, pk=kwargs.get("module_id"))
        course = module.course
        if not can_manage_course_structure(request.user, course):
            raise PermissionDenied("No tienes permiso para reordenar este curso.")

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

        lesson_ids = [
            int(value)
            for value in payload["order"]
            if not isinstance(value, bool) and str(value).isdigit()
        ]
        if len(lesson_ids) != len(payload["order"]):
            return JsonResponse(
                {"success": False, "message": "Orden inválido."}, status=400
            )
        try:
            reorder_lessons(actor=request.user, module=module, ordered_ids=lesson_ids)
        except ValueError as error:
            return JsonResponse({"success": False, "message": str(error)}, status=400)
        return JsonResponse(
            {"success": True, "message": "Orden de lecciones actualizado."}
        )


class LessonCreateView(CourseOwnerViewMixin, View):
    """Create a new lesson within a module."""

    block_types = {"title", "text", "image", "video", "file", "quiz"}

    def get_object(self):
        return get_object_or_404(Module, pk=self.kwargs["module_id"])

    def get(self, request, module_id, **kwargs):
        module = get_object_or_404(Module, pk=module_id, course__slug=kwargs["slug"])
        return render(
            request,
            "courses/builder/lesson_create.html",
            {
                "module": module,
                "course": module.course,
            },
        )

    def post(self, request, module_id, **kwargs):
        module = get_object_or_404(
            Module,
            pk=module_id,
            course__slug=kwargs["slug"],
        )
        form = LessonForm(request.POST)
        if not form.is_valid():
            if request.POST.get("next") == "editor":
                messages.error(request, "Escribe un título válido para la lección.")
                return redirect("courses:course_manage", slug=module.course.slug)
            return JsonResponse({"success": False, "errors": form.errors}, status=400)
        cleaned_data = dict(form.cleaned_data)
        cleaned_data["is_published"] = True
        lesson = create_lesson(
            actor=request.user,
            module=module,
            cleaned_data=cleaned_data,
        )
        if request.POST.get("next") == "editor":
            messages.success(request, "Lección creada. Añade sus bloques.")
            editor_url = reverse("courses:lesson_editor", args=[lesson.pk])
            initial_block = request.POST.get("open_block", "")
            if initial_block in self.block_types:
                editor_url = f"{editor_url}?add={initial_block}"
            return redirect(editor_url)
        return JsonResponse(
            {
                "success": True,
                "lesson_id": lesson.pk,
                "title": lesson.title,
                "order": lesson.order,
            }
        )


class LessonUpdateView(CourseOwnerViewMixin, View):
    """Update a lesson's title and description."""

    def get_object(self):
        return get_object_or_404(Lesson, pk=self.kwargs["pk"])

    def get(self, request, pk):
        lesson = self.get_object()
        initial_block_type = request.GET.get("add", "")
        if initial_block_type not in LessonCreateView.block_types:
            initial_block_type = ""
        return render(
            request,
            "courses/builder/lesson_editor.html",
            {
                "lesson": lesson,
                "course": lesson.module.course,
                "initial_block_type": initial_block_type,
            },
        )

    def post(self, request, pk):
        lesson = get_object_or_404(Lesson, pk=pk)
        data = request.POST.copy()
        if "is_published" not in data:
            data["is_published"] = lesson.is_published
        if "description" not in data:
            data["description"] = lesson.description
        form = LessonForm(data, instance=lesson)
        if not form.is_valid():
            return JsonResponse(
                {
                    "success": False,
                    "message": "La lección contiene errores.",
                    "errors": form.errors.get_json_data(),
                    "data": {},
                },
                status=400,
            )
        lesson = update_lesson(
            actor=request.user,
            lesson=lesson,
            cleaned_data=form.cleaned_data,
        )
        return JsonResponse(
            {
                "success": True,
                "lesson_id": lesson.pk,
                "title": lesson.title,
                "description": lesson.description,
            }
        )


class LessonPublicationView(CourseOwnerViewMixin, View):
    """Publica o devuelve a borrador una lección consumible."""

    def get_object(self):
        return get_object_or_404(Lesson, pk=self.kwargs["pk"])

    def post(self, request, pk):
        lesson = self.get_object()
        raw_value = request.POST.get("is_published")
        if raw_value not in {"true", "false"}:
            return JsonResponse(
                {"success": False, "message": "Estado de publicación inválido."},
                status=400,
            )
        try:
            lesson = set_lesson_publication(
                actor=request.user,
                lesson=lesson,
                is_published=raw_value == "true",
            )
        except ValueError as error:
            return JsonResponse({"success": False, "message": str(error)}, status=400)
        return JsonResponse(
            {
                "success": True,
                "lesson_id": lesson.pk,
                "is_published": lesson.is_published,
                "message": "Lección publicada."
                if lesson.is_published
                else "Lección guardada como borrador.",
            }
        )


class LessonDeleteView(CourseOwnerViewMixin, View):
    """Delete a lesson."""

    def get_object(self):
        return get_object_or_404(Lesson, pk=self.kwargs["pk"])

    def post(self, request, pk):
        lesson = self.get_object()
        course_slug = lesson.course.slug
        delete_lesson(actor=request.user, lesson=lesson)
        if request.POST.get("next"):
            return redirect("courses:course_manage", slug=course_slug)
        return JsonResponse({"success": True})
