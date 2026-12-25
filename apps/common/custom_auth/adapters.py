from allauth.account.adapter import DefaultAccountAdapter
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect

from apps.common.custom_auth.models.deleted_identity import validate_identity


class AccountAdapter(DefaultAccountAdapter):
    def clean_username(self, username, shallow=False):
        username = super().clean_username(username, shallow=shallow)
        validate_identity("username", username)
        return username

    def clean_email(self, email):
        email = super().clean_email(email)
        validate_identity("email", email)
        return email


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request, sociallogin):
        super().pre_social_login(request, sociallogin)
        try:
            validate_identity("email", sociallogin.user.email)
            validate_identity("username", sociallogin.user.username)
        except ValidationError:
            messages.error(request, "Esta cuenta no está disponible para registrarse.")
            raise ImmediateHttpResponse(redirect("custom_auth:login"))
