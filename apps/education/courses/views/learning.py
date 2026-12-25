from django.contrib import messages
from django.db.models import Prefetch, prefetch_related_objects
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.generic import DetailView

from apps.common.core.mixins import (
    CourseOwnerOrAssistantRequiredMixin,
    EnrolledStudentRequiredMixin,
)
from apps.education.courses.models import (
    Course,
    Lesson,
    LessonBlock,
    Quiz,
    QuizAttempt,
)
from apps.education.courses.policies import can_act_as_course_staff
from apps.learning.progress.models import CompletedLesson, CourseProgress
from apps.learning.progress.services import complete_lesson, lesson_quizzes_passed


def get_content_sequence(course):
    return _lessons_with_content(course, published_only=True)


def _lessons_with_content(course, *, published_only):
    filters = {"module__course": course, "blocks__isnull": False}
    if published_only:
        filters["is_published"] = True
    lessons = list(
        Lesson.objects.filter(**filters)
        .distinct()
        .select_related("module__course")
        .prefetch_related(
            Prefetch(
                "blocks",
                queryset=LessonBlock.objects.select_related(
                    "content_type", "lesson__module__course"
                ),
            ),
            "blocks__item",
        )
        .order_by("module__order", "order", "pk")
    )
    quizzes = [
        block.item
        for lesson in lessons
        for block in lesson.blocks.all()
        if isinstance(block.item, Quiz)
    ]
    prefetch_related_objects(quizzes, "questions__choices")
    return lessons


def _lesson_context(view, course, user=None):
    requested_filters = {
        "pk": view.kwargs["content_id"],
        "lesson__module__course": course,
    }
    if user is not None:
        requested_filters["lesson__is_published"] = True
    requested = get_object_or_404(
        LessonBlock,
        **requested_filters,
    )
    lessons = get_content_sequence(course)
    if user is None and all(lesson.pk != requested.lesson_id for lesson in lessons):
        lessons = _lessons_with_content(course, published_only=False)
    if not lessons:
        raise Http404("Este curso aún no tiene lecciones.")
    index = next(
        (i for i, lesson in enumerate(lessons) if lesson.pk == requested.lesson_id),
        None,
    )
    if index is None:
        raise Http404("El contenido no está disponible.")
    lesson = lessons[index]
    blocks = [block for block in lesson.blocks.all() if block.item is not None]
    if not blocks:
        raise Http404("Esta lección aún no tiene bloques.")
    current = next((item for item in blocks if item.pk == requested.pk), None)
    if current is None:
        raise Http404("El contenido no esta disponible.")
    for lesson_block in blocks:
        if lesson_block.content_type.model == "quiz":
            lesson_block.quiz_questions = _quiz_questions_context(lesson_block.item)
    context = {
        "lesson": lesson,
        "blocks": blocks,
        "current": current,
        "contents": lessons,
        "lesson_outline": [
            {"lesson": entry, "block": _first_available_block(entry)}
            for entry in lessons
        ],
        "current_index": index,
        "prev_content": _first_available_block(lessons[index - 1]) if index else None,
        "next_content": _first_available_block(lessons[index + 1])
        if index < len(lessons) - 1
        else None,
        "is_quiz": current.content_type.model == "quiz",
    }
    if user is not None:
        context["is_completed"] = CompletedLesson.objects.filter(
            user=user, lesson=lesson
        ).exists()
    from apps.education.reviews.policies import can_delete_comment
    from apps.education.reviews.selectors import get_course_threads_page

    review_page, reviews = get_course_threads_page(
        course, lesson=lesson, page=view.request.GET.get("reviews_page")
    )

    def annotate(comment):
        children_allowed = [annotate(child) for child in comment.thread_children]
        comment.can_delete = all(children_allowed) and can_delete_comment(
            view.request.user, comment, course=course
        )
        return comment.can_delete

    for review in reviews:
        annotate(review)
    context.update(reviews=reviews, review_page=review_page, can_reply_reviews=True)
    if context["is_quiz"]:
        context["quiz_passing"] = current.item.passing_score
        context["quiz_questions"] = current.quiz_questions
    return context


def _first_available_block(lesson):
    return next(
        (block for block in lesson.blocks.all() if block.item is not None), None
    )


class CachedCourseObjectMixin:
    def get_object(self, queryset=None):
        if not hasattr(self, "_course_object"):
            self._course_object = super().get_object(queryset)
        return self._course_object


class LessonView(CachedCourseObjectMixin, EnrolledStudentRequiredMixin, DetailView):
    model = Course
    slug_field = "slug"
    template_name = "courses/lesson.html"
    context_object_name = "course"

    def dispatch(self, request, *args, **kwargs):
        if request.method in {"GET", "HEAD"} and request.user.is_authenticated:
            course = self.get_object()
            if can_act_as_course_staff(request.user, course):
                return redirect(
                    "courses:lesson_preview",
                    slug=course.slug,
                    content_id=kwargs["content_id"],
                )
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(_lesson_context(self, self.object, self.request.user))
        context["progress"] = CourseProgress.objects.get_or_create(
            user=self.request.user, course=self.object
        )[0]
        return context

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        block = get_object_or_404(
            LessonBlock,
            pk=self.kwargs["content_id"],
            lesson__module__course=self.object,
            lesson__is_published=True,
        )
        if block.item is None:
            raise Http404("El contenido no esta disponible.")
        quiz_blocks = list(
            block.lesson.blocks.filter(content_type__model="quiz").select_related(
                "content_type"
            )
        )
        submitted_quiz_id = request.POST.get("quiz_block_id")
        if (
            not submitted_quiz_id
            and block.content_type.model == "quiz"
            and any(key.startswith("q_") for key in request.POST)
        ):
            submitted_quiz_id = block.pk
        if submitted_quiz_id:
            submitted = get_object_or_404(
                LessonBlock,
                pk=submitted_quiz_id,
                lesson=block.lesson,
                content_type__model="quiz",
            )
            return _grade_quiz_response(self, request, submitted)
        if quiz_blocks and not lesson_quizzes_passed(request.user, block.lesson):
            messages.error(request, "Debes aprobar todos los retos de la lección.")
            return redirect(
                "courses:lesson_detail",
                slug=self.object.slug,
                content_id=quiz_blocks[0].pk,
            )
        complete_lesson(request.user, block.lesson)
        messages.success(request, f"Lección superada: {block.lesson.title}")
        lessons = get_content_sequence(self.object)
        index = next(
            i for i, lesson in enumerate(lessons) if lesson.pk == block.lesson_id
        )
        if index < len(lessons) - 1:
            next_block = _first_available_block(lessons[index + 1])
            if next_block:
                return redirect(
                    "courses:lesson_detail",
                    slug=self.object.slug,
                    content_id=next_block.pk,
                )
        return redirect("courses:course_detail", slug=self.object.slug)


class LessonPreviewView(
    CachedCourseObjectMixin, CourseOwnerOrAssistantRequiredMixin, DetailView
):
    model = Course
    slug_field = "slug"
    template_name = "courses/lesson.html"
    context_object_name = "course"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(_lesson_context(self, self.object))
        context["preview"] = True
        return context


def _quiz_questions_context(quiz):
    questions = []
    for question in quiz.questions.all():
        choices = list(question.choices.all())
        questions.append(
            {
                "pk": question.pk,
                "text": question.text,
                "image": question.image,
                "video": question.video,
                "attachment": question.attachment,
                "choices": [
                    {"pk": c.pk, "text": c.text, "is_correct": c.is_correct}
                    for c in choices
                ],
                "multiple": sum(c.is_correct for c in choices) > 1,
            }
        )
    return questions


def _grade_quiz_response(view, request, block):
    quiz = block.item
    results = []
    correct_count = 0
    for question in quiz.questions.prefetch_related("choices").order_by("order", "id"):
        selected = [
            int(v) for v in request.POST.getlist(f"q_{question.pk}") if str(v).isdigit()
        ]
        choices = list(question.choices.all())
        correct = [choice.pk for choice in choices if choice.is_correct]
        for choice in choices:
            choice.is_correct_answer = choice.pk in correct
            choice.is_selected_answer = choice.pk in selected
        is_right = bool(correct) and set(selected) == set(correct)
        correct_count += int(is_right)
        results.append(
            {
                "question": question,
                "choices": choices,
                "selected_pk": selected,
                "is_right": is_right,
            }
        )
    score = int(round(correct_count / len(results) * 100)) if results else 0
    from decimal import Decimal

    points = (
        Decimal(correct_count) * quiz.effective_maximum / len(results)
        if results
        else Decimal(0)
    )
    passed = bool(results) and (
        points >= quiz.minimum_points
        if quiz.minimum_points is not None
        else score >= quiz.passing_score
    )
    QuizAttempt.objects.create(
        user=request.user,
        quiz=quiz,
        block=block,
        score=score,
        passed=passed,
        responses={str(r["question"].pk): r["selected_pk"] for r in results},
    )
    if passed and lesson_quizzes_passed(request.user, block.lesson):
        complete_lesson(request.user, block.lesson)
    context = view.get_context_data()
    context.update(
        quiz_results=results,
        quiz_score=score,
        quiz_points=points,
        quiz_maximum=quiz.effective_maximum,
        quiz_passed=passed,
        quiz_result_block_id=block.pk,
    )
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        rendered_block = next(item for item in context["blocks"] if item.pk == block.pk)
        return JsonResponse(
            {
                "html": render_to_string(
                    "courses/lesson_block.html",
                    {**context, "block": rendered_block},
                    request=request,
                ),
                "navigation": render_to_string(
                    "courses/partials/lesson_navigation.html", context, request=request
                ),
                "percentage": context["progress"].percentage,
                "passed": passed,
            }
        )
    return render(request, view.template_name, context)
