from django.contrib import admin

from .models import LearningEvent, LearningSession


@admin.register(LearningSession)
class LearningSessionAdmin(admin.ModelAdmin):
    list_display = ["user", "lesson", "started_at", "completed_at"]
    list_filter = ["started_at"]
    search_fields = ["user__username", "lesson__title", "lesson__module__course__title"]


@admin.register(LearningEvent)
class LearningEventAdmin(admin.ModelAdmin):
    list_display = ["session", "kind", "occurred_at", "position_seconds"]
    list_filter = ["kind", "occurred_at"]
    search_fields = ["session__user__username"]
