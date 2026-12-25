from django.contrib import admin

from apps.commerce.payments.models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("user", "course", "amount", "currency", "status", "created_at")
    list_filter = ("status", "currency")
    search_fields = (
        "user__username",
        "user__email",
        "course__title",
        "stripe_checkout_id",
    )
    readonly_fields = ("stripe_checkout_id", "paid_at")
