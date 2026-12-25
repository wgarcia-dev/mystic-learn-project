import datetime as dt

from django.http import JsonResponse
from django.views.generic import DetailView

from apps.education.courses.models.course import Course
from apps.learning.analytics.selectors import get_course_analytics

from ._shared import CourseOwnerViewMixin


class CourseAnalyticsView(CourseOwnerViewMixin, DetailView):
    """Real learning analytics restricted to owner or administrator."""

    model = Course
    slug_field = "slug"
    template_name = "courses/dashboard/course_analytics.html"
    context_object_name = "course"

    def _period(self):
        start_value = self.request.GET.get("start")
        end_value = self.request.GET.get("end")
        start = dt.date.fromisoformat(start_value) if start_value else None
        end = dt.date.fromisoformat(end_value) if end_value else None
        if start and end and start > end:
            raise ValueError("El inicio del periodo no puede ser posterior al final.")
        return start, end

    def get(self, request, *args, **kwargs):
        if request.GET.get("format") != "json":
            return super().get(request, *args, **kwargs)
        self.object = self.get_object()
        try:
            start, end = self._period()
        except ValueError as error:
            return JsonResponse(
                {
                    "success": False,
                    "message": str(error),
                    "errors": {"period": [str(error)]},
                    "data": {},
                },
                status=400,
            )
        return JsonResponse(
            {
                "success": True,
                "message": "",
                "errors": {},
                "data": get_course_analytics(self.object, start=start, end=end),
            }
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        try:
            start, end = self._period()
        except ValueError:
            start, end = None, None
        analytics = get_course_analytics(self.object, start=start, end=end)
        context["analytics"] = analytics
        context["module_analytics"] = analytics["module_analytics"]
        context["chart_data"] = analytics["chart_data"]
        return context
