from django.urls import path

from apps.education.enrollments.views import EnrollCourseView

app_name = "enrollments"

urlpatterns = [
    path(
        "course/<slug:slug>/enroll/",
        EnrollCourseView.as_view(),
        name="enroll",
    ),
]
