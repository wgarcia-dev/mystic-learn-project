from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from apps.common.custom_auth.models import User, UserProfile


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "role",
        "is_active",
        "is_staff",
    )
    list_filter = ("role", "is_active", "is_staff", "is_superuser", "date_joined")
    search_fields = ("username", "email", "first_name", "last_name")
    ordering = ("-date_joined",)

    fieldsets = DjangoUserAdmin.fieldsets + (
        (
            "Rol del jugador",
            {
                "fields": ("role",),
                "description": "Define el nivel de acceso: Estudiante, Ayudante, Instructor o Administrador.",
            },
        ),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        (
            "Rol del jugador",
            {
                "fields": ("role",),
                "description": "Rol inicial que se asignará a la cuenta.",
            },
        ),
    )

    def has_add_permission(self, request):
        return request.user.is_superuser and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_delete_permission(request, obj)

    def get_has_profile(self, obj):
        return hasattr(obj, "profile")

    get_has_profile.short_description = "Perfil"
    get_has_profile.boolean = True

    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "role",
        "is_active",
        "is_staff",
        "get_has_profile",
    )


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "is_instructor", "get_social_link")
    search_fields = (
        "user__username",
        "user__email",
        "user__first_name",
        "user__last_name",
    )
    list_filter = ("user__role",)

    def get_social_link(self, obj):
        return obj.social_links.get("website") or ""

    get_social_link.short_description = "Web"
