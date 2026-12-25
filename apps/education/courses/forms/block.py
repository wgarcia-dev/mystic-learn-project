import os

from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from apps.education.courses.models.content import File, Image, Text, Title, Video
from apps.education.courses.validators import (
    FILE_EXTENSIONS,
    IMAGE_EXTENSIONS,
    IMAGE_SIGNATURES,
    MAX_FILE_SIZE,
    MP4_SIGNATURES,
    VIDEO_EXTENSIONS,
    WEBM_SIGNATURES,
    validate_file_signature,
    validate_forbidden_extensions,
    validate_generic_file_content,
    validate_notebook_json,
    validate_upload_file,
)


class PrivateClearableFileInput(forms.ClearableFileInput):
    template_name = "courses/widgets/private_clearable_file_input.html"

    def is_initial(self, value):
        return bool(value and getattr(value, "name", ""))

    def format_value(self, value):
        return None

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["widget"]["private_filename"] = os.path.basename(
            getattr(value, "name", "")
        )
        return context


class ContentOnlyForm(forms.ModelForm):
    """Retain historical metadata without asking for redundant headings."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("title", "introduction"):
            if name in self.fields:
                self.fields[name].required = False
                self.fields[name].widget = forms.HiddenInput()

    def clean_title(self):
        defaults = {
            "text": "Texto",
            "video": "Video",
            "image": "Imagen",
            "file": "Archivo",
        }
        return (
            self.cleaned_data.get("title")
            or self.instance.title
            or defaults.get(self._meta.model._meta.model_name, "Contenido")
        )


class TextForm(ContentOnlyForm):
    class Meta:
        model = Text
        fields = ["title", "content", "introduction"]
        labels = {"content": "Contenido"}
        widgets = {
            "content": forms.Textarea(attrs={"rows": 10, "data-markdown": ""}),
            "introduction": forms.Textarea(attrs={"rows": 3, "data-markdown": ""}),
        }


class VideoForm(ContentOnlyForm):
    class Meta:
        model = Video
        fields = ["title", "video_file", "introduction"]
        labels = {"title": "Título", "video_file": "Archivo de video", "introduction": "Introducción"}
        widgets = {
            "video_file": PrivateClearableFileInput,
            "introduction": forms.Textarea(attrs={"rows": 3, "data-markdown": ""}),
        }

    def clean_video_file(self):
        video_file = self.cleaned_data.get("video_file")
        if video_file:
            validate_forbidden_extensions(video_file, "video")
            validate_upload_file(
                video_file,
                allowed_extensions=VIDEO_EXTENSIONS,
                max_size=2 * 1024 * 1024 * 1024,
                field_name="video",
            )
            validate_file_signature(
                video_file, (*MP4_SIGNATURES, *WEBM_SIGNATURES), "video"
            )
        return video_file

    def clean(self):
        cleaned_data = super().clean()
        video_file = cleaned_data.get("video_file")
        raw_video_file = (
            self.files.get("video_file") if hasattr(self, "files") else None
        )
        if not raw_video_file and not video_file:
            raise ValidationError(
                _(
                    "Sube un archivo de video (.mp4/.webm). "
                    "Los enlaces externos no están permitidos."
                )
            )
        cleaned_data["url"] = None
        return cleaned_data


class ImageForm(ContentOnlyForm):
    file = forms.FileField(label="Imagen")

    class Meta:
        model = Image
        fields = ["title", "file", "introduction"]
        widgets = {
            "introduction": forms.Textarea(attrs={"rows": 3, "data-markdown": ""}),
        }

    def clean_file(self):
        uploaded = self.cleaned_data.get("file")
        if uploaded:
            validate_forbidden_extensions(uploaded, "imagen")
            validate_upload_file(
                uploaded,
                allowed_extensions=IMAGE_EXTENSIONS,
                max_size=20 * 1024 * 1024,
                field_name="imagen",
            )
            validate_file_signature(uploaded, IMAGE_SIGNATURES, "imagen")
        return uploaded


class FileForm(ContentOnlyForm):
    class Meta:
        model = File
        fields = ["title", "file", "introduction"]
        widgets = {"file": PrivateClearableFileInput}

    def clean_file(self):
        uploaded = self.cleaned_data.get("file")
        if not uploaded:
            return uploaded
        validate_forbidden_extensions(uploaded, "archivo")
        validate_upload_file(
            uploaded,
            allowed_extensions=FILE_EXTENSIONS,
            max_size=MAX_FILE_SIZE,
            field_name="archivo",
        )
        validate_generic_file_content(uploaded, "archivo")
        validate_notebook_json(uploaded)
        return uploaded


class TitleForm(forms.ModelForm):
    class Meta:
        model = Title
        fields = ["title"]
        labels = {"title": "Título"}
        widgets = {"title": forms.TextInput(attrs={"placeholder": "Título del bloque"})}


__all__ = ("TitleForm", "TextForm", "VideoForm", "ImageForm", "FileForm")
