import os

from django.contrib import messages
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.generic import View
from django.views.generic.edit import CreateView, DeleteView, UpdateView

from apps.common.core.mixins import InstructorRequiredMixin
from apps.education.courses.forms import (
    CourseForm,
    FileForm,
    ImageForm,
    ModuleForm,
    QuizForm,
    TextForm,
    TitleForm,
    VideoForm,
)
from apps.education.courses.models import (
    File,
    Image,
    Lesson,
    LessonBlock,
    Quiz,
    Text,
    Title,
    Video,
)
from apps.education.courses.models.course import Course
from apps.education.courses.models.module import Module
from apps.education.courses.services.builder import (
    delete_course,
    delete_module,
    track_stored_file_changes,
)
from apps.education.courses.services.lifecycle import save_course_form
from apps.education.courses.services.quiz_builder import build_quiz_questions

from ._shared import CourseOwnerViewMixin

ITEM_MODELS = {
    "title": (Title, TitleForm),
    "text": (Text, TextForm),
    "video": (Video, VideoForm),
    "image": (Image, ImageForm),
    "file": (File, FileForm),
    "quiz": (Quiz, QuizForm),
}

ITEM_URI_NAMES = {
    "text": "texto",
    "video": "video",
    "image": "imagen",
    "file": "archivo",
    "quiz": "quiz",
}


class CourseCreateView(InstructorRequiredMixin, CreateView):
    model = Course
    form_class = CourseForm
    template_name = "courses/crud/course_create.html"

    def form_valid(self, form):
        form.instance.owner = self.request.user
        self.object = save_course_form(actor=self.request.user, form=form)
        response = redirect(self.get_success_url())
        messages.success(self.request, "Curso creado. Listo para estructurar.")
        return response

    def get_success_url(self):
        return reverse_lazy("courses:course_detail", args=[self.object.slug])


class CourseUpdateView(CourseOwnerViewMixin, UpdateView):
    model = Course
    form_class = CourseForm
    slug_field = "slug"
    template_name = "courses/crud/course_update.html"

    def get_return_url(self):
        allowed = {
            str(reverse_lazy("courses:course_list")),
            str(reverse_lazy("management:admin_dashboard")),
            str(reverse_lazy("courses:instructor_dashboard")),
            str(reverse_lazy("courses:course_manage", args=[self.object.slug])),
        }
        requested = self.request.GET.get("next")
        if requested in allowed:
            return requested
        return reverse_lazy("courses:course_list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["cancel_url"] = self.get_return_url()
        return context

    def form_valid(self, form):
        if not form.has_changed():
            return redirect(self.get_return_url())
        self.object = save_course_form(actor=self.request.user, form=form)
        response = redirect(self.get_success_url())
        messages.success(self.request, "Curso actualizado correctamente.")
        return response

    def get_success_url(self):
        return self.get_return_url()


class CourseDeleteView(CourseOwnerViewMixin, DeleteView):
    model = Course
    slug_field = "slug"
    template_name = "courses/crud/course_delete.html"
    context_object_name = "course"

    def get_success_url(self):
        return reverse_lazy("courses:course_list")

    def form_valid(self, form):
        success_url = self.get_success_url()
        try:
            delete_course(actor=self.request.user, course=self.object)
        except ValidationError as error:
            messages.error(self.request, error.messages[0])
            return redirect("courses:course_detail", slug=self.object.slug)
        messages.success(self.request, "Curso eliminado correctamente.")
        return redirect(success_url)


class ModuleCreateView(CourseOwnerViewMixin, CreateView):
    model = Module
    form_class = ModuleForm
    template_name = "courses/modules/module_form.html"

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.course = get_object_or_404(Course, slug=self.kwargs["slug"])

    def get_object(self):
        return self.course

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["course"] = self.course
        return context

    def form_valid(self, form):
        form.instance.course = self.course
        response = super().form_valid(form)
        messages.success(self.request, "Nivel creado.")
        return response

    def get_success_url(self):
        return reverse_lazy("courses:course_manage", args=[self.course.slug])


class ModuleUpdateView(CourseOwnerViewMixin, UpdateView):
    model = Module
    form_class = ModuleForm
    template_name = "courses/modules/module_form.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["course"] = self.object.course
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Nivel actualizado.")
        return response

    def get_success_url(self):
        return reverse_lazy("courses:course_manage", args=[self.object.course.slug])


class ModuleDeleteView(CourseOwnerViewMixin, DeleteView):
    model = Module
    template_name = "courses/modules/module_confirm_delete.html"
    context_object_name = "module"

    def get_success_url(self):
        return reverse_lazy("courses:course_manage", args=[self.object.course.slug])

    def form_valid(self, form):
        messages.success(self.request, f"Nivel eliminado: '{self.object.title}'")
        success_url = self.get_success_url()
        delete_module(actor=self.request.user, module=self.object)
        return redirect(success_url)


class ContentCreateView(CourseOwnerViewMixin, View):
    """Crea un contenido (text/video/imagen/archivo/quiz) dentro de un módulo."""

    template_name = "courses/contents/content_form.html"

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.module = get_object_or_404(Module, pk=kwargs["module_id"])
        self.model_name = kwargs["model_name"]
        if self.model_name not in ITEM_MODELS:
            raise Http404("Tipo de contenido no válido.")
        self.model, self.form_class = ITEM_MODELS[self.model_name]
        if self.model is Quiz:
            self.template_name = "courses/contents/quiz_form.html"

    def get_object(self):
        return self.module.course

    def _context(self, form):
        return {
            "module": self.module,
            "course": self.module.course,
            "model_uri": ITEM_URI_NAMES.get(self.model_name, self.model_name),
            "form": form,
            "updating": False,
        }

    def get(self, request, *args, **kwargs):
        context = self._context(self.form_class())
        return render(request, self.template_name, context)

    def post(self, request, *args, **kwargs):
        form = self.form_class(request.POST, request.FILES)

        if form.is_valid():
            item = form.save(commit=False)
            item.owner = request.user
            with track_stored_file_changes(item):
                item.save()
            if isinstance(item, Quiz):
                try:
                    build_quiz_questions(
                        item,
                        request.POST.get("questions_json", ""),
                        files=request.FILES,
                    )
                except ValidationError as error:
                    item.delete()
                    form.add_error(None, error)
                    return render(request, self.template_name, self._context(form))
            lesson = Lesson.objects.create(
                module=self.module,
                title=item.title,
                is_published=True,
            )
            LessonBlock.objects.create(
                lesson=lesson,
                content_type=ContentType.objects.get_for_model(self.model),
                object_id=item.pk,
            )
            messages.success(request, "Contenido añadido al nivel.")
            return redirect("courses:course_manage", slug=self.module.course.slug)

        return render(request, self.template_name, self._context(form))


class ContentUpdateView(CourseOwnerViewMixin, View):
    """Edita el modelo concreto (Text/Video/...) detrás de un Content."""

    template_name = "courses/contents/content_form.html"

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.content = get_object_or_404(LessonBlock, pk=kwargs["pk"])
        self.course = self.content.module.course
        self.form_class = self._form_for(self.content.item.__class__)
        if self.content.item.__class__ is Quiz:
            self.template_name = "courses/contents/quiz_form.html"

    def get_object(self):
        return self.course

    def _context(self, form):
        context = {
            "module": self.content.module,
            "course": self.course,
            "content": self.content,
            "model_uri": ITEM_URI_NAMES.get(
                self.content.content_type.model, "contenido"
            ),
            "form": form,
            "updating": True,
        }
        if isinstance(self.content.item, Quiz):
            questions = self.content.item.questions.prefetch_related(
                "choices"
            ).order_by("order", "id")
            serialized = []
            for q in questions:
                choices = list(q.choices.all())
                # Lista de índices de respuestas correctas (soporta selección múltiple)
                correct = [i for i, c in enumerate(choices) if c.is_correct] or [0]
                serialized.append(
                    {
                        "id": q.pk,
                        "text": q.text,
                        "image": q.image.url if q.image else "",
                        "video": reverse(
                            "courses:question_video_stream",
                            args=[self.content.pk, q.pk],
                        )
                        if q.video
                        else "",
                        "attachment": os.path.basename(q.attachment.name)
                        if q.attachment
                        else "",
                        "choices": [c.text for c in choices],
                        "correct": correct,
                    }
                )
            context["quiz_questions"] = serialized
        return context

    def get(self, request, *args, **kwargs):
        form = self.form_class(instance=self.content.item)
        return render(request, self.template_name, self._context(form))

    def post(self, request, *args, **kwargs):
        form = self.form_class(request.POST, request.FILES, instance=self.content.item)

        if form.is_valid():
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
                return render(request, self.template_name, self._context(form))
            messages.success(request, "Contenido actualizado.")
            return redirect("courses:course_manage", slug=self.course.slug)

        return render(request, self.template_name, self._context(form))

    def _form_for(self, model):
        for _, (item_model, form_class) in ITEM_MODELS.items():
            if item_model is model:
                return form_class
        raise Http404("Tipo de contenido no válido.")
