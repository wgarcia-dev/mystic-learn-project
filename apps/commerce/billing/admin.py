from django.contrib import admin

from apps.commerce.billing.models import Invoice, InvoiceSequence


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = (
        "number",
        "buyer_email",
        "course_title",
        "total",
        "currency",
        "generation_status",
        "delivery_status",
        "created_at",
    )

    list_filter = ("generation_status", "delivery_status", "currency")
    search_fields = ("number", "buyer_name", "buyer_email", "course_title")
    readonly_fields = tuple(field.name for field in Invoice._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(InvoiceSequence)
class InvoiceSequenceAdmin(admin.ModelAdmin):
    list_display = ("year", "last_value")
    readonly_fields = ("year", "last_value")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
