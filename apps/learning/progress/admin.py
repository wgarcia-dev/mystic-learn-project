from django.contrib import admin

from apps.learning.progress.models import Achievement, CompletedLesson, CourseProgress


@admin.register(CourseProgress)
class CourseProgressAdmin(admin.ModelAdmin):
    list_display = ("user", "course", "status", "percentage")
    list_filter = ("status", "course")
    search_fields = ("user__username", "user__email", "course__title")


@admin.register(CompletedLesson)
class CompletedLessonAdmin(admin.ModelAdmin):
    list_display = ("user", "lesson", "created_at")
    search_fields = ("user__username", "user__email", "lesson__module__title")


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ("user", "course", "module", "title", "created_at")
    list_filter = ("course",)
    search_fields = ("user__username", "user__email", "title")
