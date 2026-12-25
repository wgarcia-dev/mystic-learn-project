from django.urls import path

from apps.common.custom_auth.views import (
    CustomLoginView,
    CustomLogoutView,
    CustomPasswordChangeDoneView,
    CustomPasswordChangeView,
    CustomPasswordResetCompleteView,
    CustomPasswordResetConfirmView,
    CustomPasswordResetDoneView,
    CustomPasswordResetView,
    CustomPasswordSetView,
    InstructorProfileView,
    ProfileDeleteView,
    ProfileUpdateView,
    ResendVerificationView,
    SignUpView,
    VerificationSentView,
    VerifyEmailView,
)

app_name = "custom_auth"

urlpatterns = [
    path("login/", CustomLoginView.as_view(), name="login"),
    path("logout/", CustomLogoutView.as_view(), name="logout"),
    path("signup/", SignUpView.as_view(), name="signup"),
    path(
        "verification-sent/", VerificationSentView.as_view(), name="verification_sent"
    ),
    path(
        "verify-email/<uidb64>/<token>/",
        VerifyEmailView.as_view(),
        name="verify_email",
    ),
    path(
        "resend-verification/",
        ResendVerificationView.as_view(),
        name="resend_verification",
    ),
    path("profile/edit/", ProfileUpdateView.as_view(), name="profile_edit"),
    # Cambio de contraseña desde el perfil (usuario autenticado)
    path(
        "profile/password/", CustomPasswordChangeView.as_view(), name="password_change"
    ),
    path("profile/password/set/", CustomPasswordSetView.as_view(), name="password_set"),
    path(
        "profile/password/done/",
        CustomPasswordChangeDoneView.as_view(),
        name="password_change_done",
    ),
    path("profile/delete/", ProfileDeleteView.as_view(), name="profile_delete"),
    path(
        "profile/<str:username>/", InstructorProfileView.as_view(), name="profile_view"
    ),
    # Restablecimiento y recuperación de contraseña con vistas propias.
    path(
        "password-reset/",
        CustomPasswordResetView.as_view(),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        CustomPasswordResetDoneView.as_view(),
        name="password_reset_done",
    ),
    path(
        "password-reset-confirm/<uidb64>/<token>/",
        CustomPasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "password-reset-complete/",
        CustomPasswordResetCompleteView.as_view(),
        name="password_reset_complete",
    ),
]
