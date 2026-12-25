from django.urls import path

from apps.admin.management.views.categories import (
    CategoryCreateView,
    CategoryDeleteView,
    CategoryRenameView,
)
from apps.admin.management.views.courses import CourseDeleteView
from apps.admin.management.views.dashboard import AdminDashboardView, DashboardStateView
from apps.admin.management.views.users import (
    UserCreateView,
    UserDeleteView,
    UserRoleUpdateView,
    UserStatusUpdateView,
)

app_name = "management"

urlpatterns = [
    path("dashboard/state/", DashboardStateView.as_view(), name="dashboard_state"),
    path("dashboard/", AdminDashboardView.as_view(), name="admin_dashboard"),
    path("users/create/", UserCreateView.as_view(), name="user_create"),
    path(
        "users/<str:username>/role/",
        UserRoleUpdateView.as_view(),
        name="user_role_update",
    ),
    path(
        "users/<str:username>/status/",
        UserStatusUpdateView.as_view(),
        name="user_status_update",
    ),
    path("users/<str:username>/delete/", UserDeleteView.as_view(), name="user_delete"),
    path("categories/create/", CategoryCreateView.as_view(), name="category_create"),
    path(
        "categories/<slug:slug>/rename/",
        CategoryRenameView.as_view(),
        name="category_rename",
    ),
    path(
        "categories/<slug:slug>/delete/",
        CategoryDeleteView.as_view(),
        name="category_delete",
    ),
    path(
        "courses/<slug:slug>/delete/", CourseDeleteView.as_view(), name="course_delete"
    ),
]
