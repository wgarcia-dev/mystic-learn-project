from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.views.generic import ListView, TemplateView

from apps.common.core.mixins import StudentRequiredMixin
from apps.learning.progress.gamification import ranked_students, user_rank, user_xp


class LeaderboardView(LoginRequiredMixin, TemplateView):
    """Ranking global de jugadores por XP acumulado."""

    template_name = "progress/leaderboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        page = Paginator(ranked_students(), 20).get_page(self.request.GET.get("page"))
        context["page_obj"] = page
        context["leaderboard"] = page.object_list
        context["player_count"] = page.paginator.count
        context["user_xp"] = user_xp(self.request.user)
        context["user_rank"], _ = user_rank(self.request.user)
        return context


class StudentDashboardView(StudentRequiredMixin, TemplateView):
    """'Mi partida': panel del estudiante con sus cursos, progreso y logros."""

    template_name = "courses/dashboard/student_dashboard.html"

    def test_func(self):
        user = self.request.user
        if not user.is_authenticated:
            return False
        return user.role == user.Role.STUDENT or user.is_superuser

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user

        enrollment_page = Paginator(
            user.enrollments.select_related("course")
            .prefetch_related("course__modules")
            .order_by("-created_at", "-pk"),
            9,
        ).get_page(self.request.GET.get("course_page"))
        enrolled_courses = [enrollment.course for enrollment in enrollment_page]

        progresses = {
            p.course_id: p
            for p in user.course_progresses.filter(
                course_id__in=[course.pk for course in enrolled_courses]
            )
        }
        for course in enrolled_courses:
            progress = progresses.get(course.pk)
            course.student_progress = progress

        context["enrolled_courses"] = enrolled_courses
        context["enrollment_page"] = enrollment_page
        achievements = user.achievements.select_related("course", "module")
        certificates = user.certificates.select_related("course")
        context["achievements"] = list(achievements[:12])
        context["certificates"] = list(certificates[:6])
        context["achievement_count"] = achievements.count()
        context["certificate_count"] = certificates.count()
        context["activity_counts"] = {
            "lessons": user.completed_lessons.count(),
            "achievements": context["achievement_count"],
            "courses": context["certificate_count"],
        }
        context["recent_notifications"] = list(user.notifications.all()[:5])
        context["xp"] = user_xp(user)
        breakdown = None
        try:
            from apps.learning.progress.gamification import xp_breakdown

            breakdown = xp_breakdown(user)
        except Exception:
            breakdown = None
        context["xp_breakdown"] = breakdown
        context["rank"], _ = user_rank(user)

        level_number, level_name = None, "Novato"
        try:
            from apps.learning.progress.gamification import player_level

            level_number, level_name = player_level(context["xp"])
        except Exception:
            pass
        context["level_number"] = level_number
        context["level_name"] = level_name

        return context


class StudentDashboardRedirectView(StudentRequiredMixin, LoginRequiredMixin):
    """Compat: redirige el enlace 'Mi partida' al dashboard del estudiante."""

    def get(self, request, *args, **kwargs):
        from django.shortcuts import redirect

        return redirect("courses:student_dashboard")
