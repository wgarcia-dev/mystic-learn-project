from django.db.models import Avg, Count, Prefetch
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.views.generic import DetailView, ListView

from apps.education.courses.models import Category, Course, Lesson, Module
from apps.education.courses.models.course import LEVEL_CHOICES
from apps.education.courses.policies import (
    can_enroll_in_course,
    can_manage_course_structure,
    is_admin,
    is_assigned_assistant,
)
from apps.education.courses.selectors.catalog import filter_courses
from apps.education.enrollments.models import Enrollment
from apps.education.reviews.models import Review
from apps.education.reviews.policies import (
    can_delete_comment,
    can_participate_in_course_discussion,
)
from apps.education.reviews.selectors import get_course_threads_page
from apps.learning.progress.models import (
    CompletedLesson,
    CourseProgress,
)


class CourseListView(ListView):
    model = Course
    template_name = "courses/crud/course_list.html"
    context_object_name = "courses"
    paginate_by = 9

    def get_queryset(self):
        queryset = filter_courses(
            query=self.request.GET.get("q", "").strip(),
            category_slug=self.request.GET.get("category", "").strip(),
            level=self.request.GET.get("level", "").strip(),
            price_kind=self.request.GET.get("price", "").strip(),
            sort=self.request.GET.get("sort", "").strip(),
            page=self.request.GET.get("page", 1),
        )

        user = self.request.user
        if (
            user.is_authenticated
            and user.role == user.Role.ASSISTANT
            and not user.is_superuser
        ):
            return queryset.filter(assistants=user)
        if is_admin(user):
            return queryset
        if user.is_authenticated and user.role == user.Role.INSTRUCTOR:
            return queryset.filter(owner=user)
        return queryset.filter(is_active=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        if user.is_authenticated:
            context["enrolled_ids"] = set(
                user.enrollments.values_list("course_id", flat=True)
            )
            context["completed_course_ids"] = set(
                user.course_progresses.filter(
                    status=CourseProgress.StatusChoices.COMPLETED
                ).values_list("course_id", flat=True)
            )
        else:
            context["enrolled_ids"] = set()
            context["completed_course_ids"] = set()

        context["is_admin_view"] = is_admin(user)
        context["categories"] = Category.objects.order_by("name")
        context["level_choices"] = LEVEL_CHOICES
        context["active_filters"] = {
            "q": self.request.GET.get("q", ""),
            "category": self.request.GET.get("category", ""),
            "level": self.request.GET.get("level", ""),
            "price": self.request.GET.get("price", ""),
            "sort": self.request.GET.get("sort", ""),
        }
        pagination_params = self.request.GET.copy()
        pagination_params.pop("page", None)
        context["pagination_query"] = pagination_params.urlencode()
        return context

    def render_to_response(self, context, **response_kwargs):
        if self.request.headers.get("X-Requested-With") == "XMLHttpRequest":
            html = render_to_string(
                "courses/catalog/course_results.html",
                {
                    "courses": context["courses"],
                    "enrolled_ids": context["enrolled_ids"],
                    "completed_course_ids": context["completed_course_ids"],
                    "page_obj": context["page_obj"],
                    "page_param": "page",
                    "pagination_query": context["pagination_query"],
                },
                request=self.request,
            )
            return JsonResponse(
                {
                    "success": True,
                    "message": "",
                    "errors": {},
                    "data": {
                        "html": html,
                        "filters": {
                            "categories": list(
                                context["categories"].values("slug", "name")
                            )
                        },
                    },
                },
                **response_kwargs,
            )
        return super().render_to_response(context, **response_kwargs)


class CourseDetailView(DetailView):
    model = Course
    slug_field = "slug"
    template_name = "courses/course_detail.html"
    context_object_name = "course"

    def get_queryset(self):
        lesson_queryset = (
            Lesson.objects.filter(is_published=True, blocks__isnull=False)
            .distinct()
            .prefetch_related("blocks__content_type")
            .order_by("order", "pk")
        )
        module_queryset = Module.objects.prefetch_related(
            Prefetch("lessons", queryset=lesson_queryset),
        ).order_by("order", "pk")
        return Course.objects.select_related(
            "owner", "owner__profile"
        ).prefetch_related(
            "assistants",
            "categories",
            Prefetch("modules", queryset=module_queryset),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        course = self.object
        user = self.request.user
        is_authenticated = user.is_authenticated

        is_assistant = is_assigned_assistant(user, course)
        is_owner = can_manage_course_structure(user, course)
        is_course_staff = is_owner or is_assistant
        is_enrolled = (
            can_enroll_in_course(user)
            and Enrollment.objects.filter(user=user, course=course).exists()
        )

        context.update(
            is_enrolled=is_enrolled,
            is_owner=is_owner,
            is_assistant=is_assistant,
            can_moderate_reviews=is_course_staff,
            can_staff_comment=is_course_staff,
            can_enroll=can_enroll_in_course(user),
            can_reply_reviews=can_participate_in_course_discussion(user, course),
            can_rate=(
                is_enrolled and not is_course_staff and user.role == user.Role.STUDENT
            ),
        )

        completed_lesson_ids = set()
        if is_authenticated:
            completed_lesson_ids = set(
                CompletedLesson.objects.filter(
                    user=user, lesson__module__course=course
                ).values_list("lesson_id", flat=True)
            )

        modules = list(course.modules.all())
        first_content_id = None
        previous_cleared = True
        for module in modules:
            lessons = list(module.lessons.all())
            module.lessons_cache = lessons
            module.total = len(lessons)
            module.completed_count = sum(
                lesson.pk in completed_lesson_ids for lesson in lessons
            )
            module.contents_cache = [
                block for lesson in lessons for block in lesson.blocks.all()
            ]
            module.cleared = module.total > 0 and module.completed_count >= module.total
            module.unlocked = is_enrolled or previous_cleared
            previous_cleared = module.cleared
            if first_content_id is None and module.contents_cache:
                first_content_id = module.contents_cache[0].pk

        context.update(
            modules=modules,
            syllabus_modules=(
                modules
                if is_course_staff
                else [module for module in modules if module.total]
            ),
            can_preview=is_course_staff,
            completed_ids=completed_lesson_ids,
            first_content_id=(
                first_content_id if is_enrolled or is_course_staff else None
            ),
        )

        review_page, reviews = get_course_threads_page(
            course, page=self.request.GET.get("reviews_page")
        )

        def annotate_delete_permission(comment):
            descendant_permissions = [
                annotate_delete_permission(child) for child in comment.thread_children
            ]
            comment.can_delete = all(descendant_permissions) and can_delete_comment(
                user,
                comment,
                course=course,
                assigned_assistant=is_assistant,
            )
            return comment.can_delete

        for review in reviews:
            annotate_delete_permission(review)
        context.update(
            reviews=reviews,
            review_page=review_page,
            rating_count=Review.objects.filter(
                course=course, lesson__isnull=True, parent__isnull=True,
                rating__isnull=False,
            ).count(),
            user_review=(
                Review.objects.filter(
                    user=user,
                    course=course,
                    parent__isnull=True,
                    rating__isnull=False,
                ).first()
                if is_authenticated
                else None
            ),
        )

        if is_enrolled:
            progress, _ = CourseProgress.objects.get_or_create(user=user, course=course)
            context.update(
                progress=progress,
                achievements=list(user.achievements.filter(course=course)),
                certificate=user.certificates.filter(course=course).first(),
            )

        instructor_metrics = Review.objects.filter(
            course__owner=course.owner,
            parent__isnull=True,
            rating__isnull=False,
        ).aggregate(count=Count("pk"), average=Avg("rating"))
        context.update(
            instructor_courses_count=Course.objects.filter(owner=course.owner).count(),
            instructor_students_count=Enrollment.objects.filter(
                course__owner=course.owner
            )
            .values("user_id")
            .distinct()
            .count(),
            instructor_reviews_count=instructor_metrics["count"],
            instructor_rating=instructor_metrics["average"],
        )
        return context
