from django.contrib import admin

from apps.education.notifications.models import Notification, OutboundEmail


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "title", "kind", "is_read", "created_at")
    list_filter = ("is_read", "kind")
    search_fields = ("user__username", "user__email", "title")
    readonly_fields = ("created_at", "updated_at")


@admin.register(OutboundEmail)
class OutboundEmailAdmin(admin.ModelAdmin):
    list_display = (
        "recipient",
        "template_key",
        "status",
        "attempts",
        "sent_at",
        "created_at",
    )
    list_filter = ("status", "template_key")
    search_fields = ("recipient", "template_key", "subject")
    readonly_fields = tuple(field.name for field in OutboundEmail._meta.fields)

    def get_readonly_fields(self, request, obj=None):
        return self.readonly_fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
