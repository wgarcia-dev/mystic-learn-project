from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction

from apps.common.core.upload_validation import (
    IMAGE_EXTENSIONS,
    IMAGE_SIGNATURES,
    MAX_IMAGE_SIZE,
    validate_file_signature,
    validate_forbidden_extensions,
    validate_upload_file,
)
from apps.common.custom_auth.models.profile import UserProfile

User = get_user_model()


class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True)

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Este correo ya está registrado.")
        return email

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "email", "first_name", "last_name")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in self.fields.values():
            field.help_text = None
        # Aplicar clases y placeholders por defecto para mejorar la consistencia UI
        widget_map = {
            "username": {
                "placeholder": "Nombre de usuario",
                "class": "crud-form arcade-input",
            },
            "email": {
                "placeholder": "correo@ejemplo.com",
                "class": "crud-form arcade-input",
            },
            "first_name": {"placeholder": "Nombre", "class": "crud-form arcade-input"},
            "last_name": {
                "placeholder": "Apellidos",
                "class": "crud-form arcade-input",
            },
            "password1": {
                "placeholder": "Contraseña",
                "class": "crud-form arcade-input",
            },
            "password2": {
                "placeholder": "Repite la contraseña",
                "class": "crud-form arcade-input",
            },
        }

        for name, attrs in widget_map.items():
            if name in self.fields:
                existing = self.fields[name].widget.attrs
                # Combina clases y atributos sin sobrescribir la configuración previa.
                existing.update({"placeholder": attrs.get("placeholder", "")})
                # Combinar clases si ya existen
                prev_class = existing.get("class", "")
                new_class = attrs.get("class", "")
                existing["class"] = (prev_class + " " + new_class).strip()


class ProfileUpdateForm(forms.ModelForm):
    """Formulario combinado: datos del User + datos del UserProfile."""

    avatar = forms.ImageField(
        required=False,
        widget=forms.FileInput(),
    )

    first_name = forms.CharField(
        required=False,
        max_length=150,
        widget=forms.TextInput(attrs={"placeholder": "Nombre"}),
    )
    last_name = forms.CharField(
        required=False,
        max_length=150,
        widget=forms.TextInput(attrs={"placeholder": "Apellidos"}),
    )
    email = forms.EmailField(
        required=False,
        widget=forms.EmailInput(attrs={"placeholder": "correo@ejemplo.com"}),
    )
    bio = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 4,
                "placeholder": "Cuéntanos quién eres, jugador...",
            }
        ),
    )
    website = forms.URLField(
        required=False,
        widget=forms.URLInput(attrs={"placeholder": "https://mi-sitio.com"}),
    )
    linkedin = forms.URLField(
        required=False,
        widget=forms.URLInput(attrs={"placeholder": "https://linkedin.com/in/..."}),
    )
    github = forms.URLField(
        required=False,
        widget=forms.URLInput(attrs={"placeholder": "https://github.com/..."}),
    )

    class Meta:
        model = UserProfile
        fields = ("avatar",)

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        if avatar:
            validate_forbidden_extensions(avatar, "avatar")
            validate_upload_file(
                avatar,
                allowed_extensions=IMAGE_EXTENSIONS,
                max_size=MAX_IMAGE_SIZE,
                field_name="avatar",
            )
            validate_file_signature(avatar, IMAGE_SIGNATURES, "avatar")
        return avatar

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        self.user = user
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["first_name"].initial = user.first_name
            self.fields["last_name"].initial = user.last_name
            self.fields["email"].initial = user.email
        if self.instance and self.instance.pk:
            self.fields["bio"].initial = self.instance.bio
            links = self.instance.social_links or {}
            self.fields["website"].initial = links.get("website", "")
            self.fields["linkedin"].initial = links.get("linkedin", "")
            self.fields["github"].initial = links.get("github", "")
        self.fields["avatar"].widget.attrs.update(
            {
                "data-image-input": "",
                "accept": "image/jpeg,image/png,image/gif,image/webp",
                "aria-describedby": (
                    "id_avatar_helptext id_avatar_client_error id_avatar_error"
                ),
            }
        )
        self.fields["avatar"].help_text = "JPG, PNG, GIF o WebP. Máximo 5 MB."

    def clean_email(self):
        from apps.common.custom_auth.models.deleted_identity import validate_identity

        email = self.cleaned_data.get("email", "").strip()
        validate_identity("email", email)
        if (
            email
            and User.objects.filter(email__iexact=email)
            .exclude(pk=getattr(self.user, "pk", None))
            .exists()
        ):
            raise forms.ValidationError("Este correo ya está registrado.")
        return email

    def save(self, user=None, commit=True):
        profile = super().save(commit=False)
        profile.bio = self.cleaned_data.get("bio", "")
        profile.social_links = {
            "website": self.cleaned_data.get("website", ""),
            "linkedin": self.cleaned_data.get("linkedin", ""),
            "github": self.cleaned_data.get("github", ""),
        }

        if user is not None:
            user.first_name = self.cleaned_data.get("first_name", "")
            user.last_name = self.cleaned_data.get("last_name", "")
            user.email = self.cleaned_data.get("email", "")

        if commit:
            with transaction.atomic():
                profile.save()
                if user is not None:
                    user.save()
        return profile
