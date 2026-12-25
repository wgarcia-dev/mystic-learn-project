from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from apps.education.courses.models.category import Category
from apps.education.courses.models.content import File, Image, Quiz, Text, Video
from apps.education.courses.models.course import LEVEL_CHOICES, Course
from apps.education.courses.models.module import Module
from apps.education.courses.validators import (
    FILE_EXTENSIONS,
    GIF_SIGNATURES,
    IMAGE_EXTENSIONS,
    IMAGE_SIGNATURES,
    JPEG_SIGNATURES,
    MAX_FILE_SIZE,
    MAX_IMAGE_SIZE,
    MP4_SIGNATURES,
    PNG_SIGNATURE,
    VIDEO_EXTENSIONS,
    WEBM_SIGNATURES,
    WEBP_SIGNATURE,
    validate_file_signature,
    validate_forbidden_extensions,
    validate_upload_file,
)

User = get_user_model()

DEFAULT_CATEGORY_NAMES = (
    "Desarrollo Web",
    "Python",
    "Diseño",
    "Videojuegos",
    "Data Science",
    "Marketing Digital",
    "Ofimática",
    "Negocios",
)


def ensure_default_categories():
    for name in DEFAULT_CATEGORY_NAMES:
        Category.objects.get_or_create(name=name)
    return Category.objects.all().order_by("name")


class CourseForm(forms.ModelForm):
    image = forms.ImageField(
        required=False,
        widget=forms.FileInput(),
    )
    categories = forms.ModelMultipleChoiceField(
        queryset=Category.objects.none(),
        required=False,
        widget=forms.SelectMultiple(attrs={"class": "crud-form arcade-select"}),
        label="Categorías",
    )
    assistants = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(role=User.Role.ASSISTANT, is_active=True),
        required=False,
        widget=forms.SelectMultiple(attrs={"class": "crud-form arcade-select"}),
        label="Ayudantes asignados",
        help_text="Opcional: asigna uno o más ayudantes al curso si ya existen en el sistema.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["categories"].queryset = Category.objects.order_by("name")
        self.fields["assistants"].queryset = User.objects.filter(
            role=User.Role.ASSISTANT, is_active=True
        )
        self.fields["image"].widget.attrs.update(
            {
                "data-image-input": "",
                "accept": "image/jpeg,image/png,image/gif,image/webp",
                "aria-describedby": (
                    "id_image_helptext id_image_client_error id_image_error"
                ),
            }
        )

    class Meta:
        model = Course
        fields = [
            "title",
            "overview",
            "price",
            "level",
            "image",
            "categories",
            "assistants",
        ]
        widgets = {
            "overview": forms.Textarea(attrs={"rows": 6, "data-markdown": ""}),
            "level": forms.Select(choices=LEVEL_CHOICES),
            "price": forms.NumberInput(attrs={"min": "0", "step": "0.01"}),
        }
        labels = {
            "title": "Título",
            "overview": "Descripción general",
            "price": "Precio",
            "level": "Nivel",
            "image": "Portada",
        }
        help_texts = {
            "price": "Ingresa 0 para curso gratuito.",
            "overview": "Soporta Markdown.",
            "image": "JPG, PNG, GIF o WebP. Máximo 5 MB.",
        }

    def clean(self):
        cleaned_data = super().clean()

        # Validar la imagen de portada del curso
        image = cleaned_data.get("image")
        if image:
            validate_forbidden_extensions(image, "imagen de portada")
            validate_upload_file(
                image,
                allowed_extensions=IMAGE_EXTENSIONS,
                max_size=MAX_IMAGE_SIZE,
                field_name="imagen de portada",
            )
            validate_file_signature(
                image,
                IMAGE_SIGNATURES,
                "imagen de portada",
            )

        return cleaned_data
