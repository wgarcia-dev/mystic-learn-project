from django.core.paginator import Paginator
from django.db.models import Count, F, IntegerField, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import redirect
from django.views.generic import DetailView, TemplateView

from apps.common.core.mixins import InstructorRequiredMixin
from apps.education.courses.models.course import Course
from apps.education.courses.models.content import Lesson
from apps.education.courses.models.module import Module
from apps.education.enrollments.models.enrollment import Enrollment
from apps.learning.progress.models.progress import CourseProgress

from ._shared import CourseOwnerViewMixin


class InstructorDashboardView(InstructorRequiredMixin, TemplateView):
    template_name = "courses/dashboard/instructor_dashboard.html"

    def get_template_names(self):
        if self.request.user.role == self.request.user.Role.ASSISTANT:
            return ["courses/dashboard/assistant_dashboard.html"]
        return [self.template_name]

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.is_admin_user:
            return redirect("management:admin_dashboard")
        return super().dispatch(request, *args, **kwargs)

    def test_func(self):
        user = self.request.user
        if not user.is_authenticated:
            return False

        return (
            user.role in {user.Role.INSTRUCTOR, user.Role.ASSISTANT, user.Role.ADMIN}
            or user.is_superuser
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user

        if user.role == user.Role.ADMIN or user.is_superuser:
            base_courses = Course.objects.all()
        elif user.role == user.Role.INSTRUCTOR:
            base_courses = user.courses.all()
        else:
            base_courses = user.assisted_courses.all()

        def related_count(queryset, group_field):
            return Coalesce(
                Subquery(
                    queryset.order_by()
                    .values(group_field)
                    .annotate(total=Count("pk"))
                    .values("total")[:1],
                    output_field=IntegerField(),
                ),
                Value(0),
            )

        dashboard_courses = base_courses.annotate(
            enroll_count=related_count(
                Enrollment.objects.filter(course_id=OuterRef("pk")), "course_id"
            ),
            module_count=related_count(
                Module.objects.filter(course_id=OuterRef("pk")), "course_id"
            ),
            lesson_count=related_count(
                Lesson.objects.filter(module__course_id=OuterRef("pk")),
                "module__course_id",
            ),
            completed_students=related_count(
                CourseProgress.objects.filter(
                    course_id=OuterRef("pk"),
                    status=CourseProgress.StatusChoices.COMPLETED,
                ),
                "course_id",
            ),
        ).select_related("owner")

        can_view_financials = user.role != user.Role.ASSISTANT
        totals = dashboard_courses.aggregate(
            total_courses=Count("pk"),
            active_courses=Count("pk", filter=Q(is_active=True)),
            total_students=Sum("enroll_count"),
            total_lessons=Sum("lesson_count"),
            total_revenue=Sum(F("enroll_count") * F("price")),
        )

        completed_pass = (
            CourseProgress.objects.filter(
                course__in=base_courses,
                status=CourseProgress.StatusChoices.COMPLETED,
            )
            .values("user_id")
            .distinct()
            .count()
        )

        course_page = Paginator(dashboard_courses, 6).get_page(
            self.request.GET.get("page")
        )
        for course in course_page:
            course.revenue = (
                round(course.enroll_count * float(course.price), 2)
                if can_view_financials
                else None
            )
            course.completion_rate = (
                round(course.completed_students / course.enroll_count * 100, 1)
                if course.enroll_count
                else 0
            )
        context["courses"] = course_page
        context["course_page"] = course_page
        context["total_courses"] = totals["total_courses"]
        context["active_courses"] = totals["active_courses"]
        context["total_students"] = totals["total_students"] or 0
        context["total_revenue"] = round(totals["total_revenue"] or 0, 2)
        context["total_lessons"] = totals["total_lessons"] or 0
        context["completed_pass"] = completed_pass
        context["assistant_count"] = (
            user.__class__.objects.filter(assisted_courses__in=base_courses)
            .distinct()
            .count()
            if can_view_financials
            else 0
        )
        context["can_view_financials"] = can_view_financials

        return context


class CourseManageView(CourseOwnerViewMixin, DetailView):
    """Estructura del curso: módulos y contenidos, para el instructor owner."""

    model = Course
    slug_field = "slug"
    template_name = "courses/dashboard/course_manage.html"
    context_object_name = "course"

    def get_queryset(self):
        return Course.objects.select_related("owner")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        modules = self.object.modules.prefetch_related(
            "lessons__blocks__content_type"
        ).order_by("order")
        context["modules"] = Paginator(modules, 5).get_page(
            self.request.GET.get("module_page")
        )
        return context
