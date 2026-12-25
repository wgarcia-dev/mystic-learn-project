from django.urls import path

from apps.learning.progress.views import LeaderboardView, StudentDashboardView

app_name = "progress"

urlpatterns = [
    path("leaderboard/", LeaderboardView.as_view(), name="leaderboard"),
    path("my-game/", StudentDashboardView.as_view(), name="student_dashboard"),
]
