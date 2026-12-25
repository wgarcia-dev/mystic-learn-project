from django.urls import include, path

from apps.education.courses.views.analytics import CourseAnalyticsView
from apps.education.courses.views.api import (
    BlockCreateView,
    BlockDeleteView,
    BlockReorderView,
    BlockUpdateView,
    ContentDeleteView,
    ContentMoveView,
    ContentReorderView,
    LessonCreateView,
    LessonDeleteView,
    LessonPublicationView,
    LessonUpdateView,
    ModuleMoveView,
    ModuleReorderView,
)
from apps.education.courses.views.builder import (
    ContentCreateView,
    ContentUpdateView,
    CourseCreateView,
    CourseDeleteView,
    CourseUpdateView,
    ModuleCreateView,
    ModuleDeleteView,
    ModuleUpdateView,
)
from apps.education.courses.views.catalog import CourseDetailView, CourseListView
from apps.education.courses.views.dashboard import (
    CourseManageView,
    InstructorDashboardView,
)
from apps.education.courses.views.downloads import (
    BlockFileDownloadView,
    QuestionAttachmentDownloadView,
)
from apps.education.courses.views.learning import LessonPreviewView, LessonView
from apps.education.courses.views.lifecycle import CourseStatusView
from apps.education.courses.views.video import VideoStreamView

app_name = "courses"

urlpatterns = [
    path(
        "course/<slug:slug>/status/", CourseStatusView.as_view(), name="course_status"
    ),
    path(
        "blocks/<int:block_id>/video/", VideoStreamView.as_view(), name="video_stream"
    ),
    path(
        "blocks/<int:block_id>/questions/<int:question_id>/video/",
        VideoStreamView.as_view(),
        name="question_video_stream",
    ),
    path("dashboard/", InstructorDashboardView.as_view(), name="instructor_dashboard"),
    path("course-list/", CourseListView.as_view(), name="course_list"),
    path("course/create/", CourseCreateView.as_view(), name="course_create"),
    path("course/<slug:slug>/", CourseDetailView.as_view(), name="course_detail"),
    path(
        "course/<slug:slug>/manage/", CourseManageView.as_view(), name="course_manage"
    ),
    path(
        "course/<slug:slug>/analytics/",
        CourseAnalyticsView.as_view(),
        name="course_analytics",
    ),
    path(
        "course/<slug:slug>/update/", CourseUpdateView.as_view(), name="course_update"
    ),
    path(
        "course/<slug:slug>/delete/", CourseDeleteView.as_view(), name="course_delete"
    ),
    path(
        "course/<slug:slug>/module/create/",
        ModuleCreateView.as_view(),
        name="module_create",
    ),
    path("module/<int:pk>/update/", ModuleUpdateView.as_view(), name="module_update"),
    path("module/<int:pk>/delete/", ModuleDeleteView.as_view(), name="module_delete"),
    path(
        "module/<int:pk>/move/<str:direction>/",
        ModuleMoveView.as_view(),
        name="module_move",
    ),
    path(
        "module/<int:module_id>/content/<str:model_name>/create/",
        ContentCreateView.as_view(),
        name="content_create",
    ),
    path(
        "module/<int:module_id>/contents/reorder/",
        ContentReorderView.as_view(),
        name="content_reorder",
    ),
    path(
        "content/<int:pk>/update/", ContentUpdateView.as_view(), name="content_update"
    ),
    path(
        "content/<int:pk>/delete/", ContentDeleteView.as_view(), name="content_delete"
    ),
    path(
        "content/<int:pk>/move/<str:direction>/",
        ContentMoveView.as_view(),
        name="content_move",
    ),
    path(
        "course/<slug:slug>/lesson/<int:content_id>/",
        LessonView.as_view(),
        name="lesson_detail",
    ),
    path(
        "course/<slug:slug>/lesson/<int:content_id>/preview/",
        LessonPreviewView.as_view(),
        name="lesson_preview",
    ),
    path(
        "course/<slug:slug>/module/<int:module_id>/lessons/create/",
        LessonCreateView.as_view(),
        name="lesson_create",
    ),
    path("lesson/<int:pk>/editor/", LessonUpdateView.as_view(), name="lesson_editor"),
    path("lesson/<int:pk>/update/", LessonUpdateView.as_view(), name="lesson_update"),
    path(
        "lesson/<int:pk>/publication/",
        LessonPublicationView.as_view(),
        name="lesson_publication",
    ),
    path("lesson/<int:pk>/delete/", LessonDeleteView.as_view(), name="lesson_delete"),
    path(
        "course/<slug:slug>/lesson/<int:lesson_id>/blocks/<str:block_type>/create/",
        BlockCreateView.as_view(),
        name="block_create",
    ),
    path("block/<int:pk>/update/", BlockUpdateView.as_view(), name="block_update"),
    path("block/<int:pk>/delete/", BlockDeleteView.as_view(), name="block_delete"),
    path(
        "lesson/<int:lesson_id>/blocks/reorder/",
        BlockReorderView.as_view(),
        name="block_reorder",
    ),
    path(
        "lesson/<int:lesson_id>/block/<int:block_id>/download/",
        BlockFileDownloadView.as_view(),
        name="block_download",
    ),
    path(
        "block/<int:block_id>/question/<int:question_id>/download/",
        QuestionAttachmentDownloadView.as_view(),
        name="question_attachment_download",
    ),
    path(
        "course/<slug:slug>/module/reorder/",
        ModuleReorderView.as_view(),
        name="module_reorder",
    ),
    path(
        "catalog/", include("apps.education.courses.urls_catalog", namespace="catalog")
    ),
]
