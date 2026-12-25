from django import forms
from django.contrib.auth import get_user_model

from apps.common.custom_auth.forms import CustomUserCreationForm
from apps.education.courses.models.category import Category

User = get_user_model()


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "crud-form arcade-input",
                    "placeholder": "Nombre de la categoría",
                }
            )
        }


class AdminUserCreationForm(CustomUserCreationForm):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={"class": "crud-form arcade-input"}),
        label="Correo electrónico",
    )

    role = forms.ChoiceField(
        choices=User.Role.choices,
        widget=forms.Select(attrs={"class": "crud-form arcade-select"}),
        label="Rol",
    )

    password1 = forms.CharField(
        required=False,
        label="Contraseña inicial (opcional)",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
                "class": "crud-form arcade-input",
                "placeholder": "Contraseña inicial",
            }
        ),
    )

    password2 = forms.CharField(
        required=False,
        label="Confirmar contraseña",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
                "class": "crud-form arcade-input",
                "placeholder": "Repite la contraseña",
            }
        ),
    )

    class Meta(CustomUserCreationForm.Meta):
        model = User
        fields = (
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "password1",
            "password2",
        )

    def __init__(self, *args, allow_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.pop("autofocus", None)
        if not allow_admin:
            self.fields["role"].choices = [
                (role, label) for role, label in User.Role.choices if role != User.Role.ADMIN
            ]

    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if bool(password1) != bool(password2):
            missing_field = "password2" if password1 else "password1"
            self.add_error(
                missing_field,
                "Completa ambos campos de contraseña o deja ambos vacíos.",
            )

        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)

        if self.cleaned_data.get("password1"):
            user.password_setup_pending = False
        else:
            import secrets

            user.set_password(secrets.token_urlsafe(32))
            user.password_setup_pending = True

        user.role = self.cleaned_data.get("role", User.Role.STUDENT)

        if commit:
            user.save()

        return user
