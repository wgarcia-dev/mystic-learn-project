from django import forms

from apps.education.courses.models.module import Module


class ModuleForm(forms.ModelForm):
    class Meta:
        model = Module
        fields = ["title", "description"]
        labels = {"title": "Título del nivel", "description": "Descripción"}
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "data-markdown": ""}),
        }
