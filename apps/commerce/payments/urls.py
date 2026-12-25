from django.urls import path

from apps.commerce.payments.views import (
    CheckoutConfirmView,
    CheckoutView,
    PaymentConfirmView,
    PaymentStatusView,
    PaymentSuccessView,
    StripeWebhookView,
)

app_name = "payments"

urlpatterns = [
    path("status/<uuid:public_id>/", PaymentStatusView.as_view(), name="status"),
    path("checkout/<slug:slug>/", CheckoutView.as_view(), name="checkout"),
    path(
        "confirm/<uuid:public_id>/",
        CheckoutConfirmView.as_view(),
        name="checkout_confirm",
    ),
    path(
        "confirm/<uuid:public_id>/pay/",
        PaymentConfirmView.as_view(),
        name="confirm_pay",
    ),
    path("success/<uuid:public_id>/", PaymentSuccessView.as_view(), name="success"),
    path("webhook/", StripeWebhookView.as_view(), name="webhook"),
]
