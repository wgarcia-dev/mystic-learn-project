from django.urls import path

from apps.education.courses.views.catalog import CourseListView

app_name = "catalog"

urlpatterns = [
    path("", CourseListView.as_view(), name="course_list"),
]
