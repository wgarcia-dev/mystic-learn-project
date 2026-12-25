from django import forms

from apps.education.courses.models.content import Quiz


class QuizForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("title", "description", "passing_score"):
            self.fields[name].required = False
            self.fields[name].widget = forms.HiddenInput()

    def clean_title(self):
        return self.cleaned_data.get("title") or self.instance.title or "Cuestionario"

    def clean_passing_score(self):
        value = self.cleaned_data.get("passing_score")
        return value if value is not None else self.instance.passing_score

    def clean(self):
        data = super().clean()
        maximum, minimum = data.get("maximum_points"), data.get("minimum_points")
        if minimum is not None and maximum is None:
            self.add_error(
                "maximum_points", "Define el máximo para usar un mínimo en puntos."
            )
        if maximum is not None and minimum is not None and minimum > maximum:
            self.add_error(
                "minimum_points", "El mínimo no puede superar el puntaje máximo."
            )
        return data

    class Meta:
        model = Quiz
        fields = [
            "title",
            "description",
            "passing_score",
            "maximum_points",
            "minimum_points",
        ]
        labels = {
            "maximum_points": "Puntaje máximo",
            "minimum_points": "Puntaje mínimo para aprobar",
        }
        help_texts = {
            "maximum_points": "Se reparte por igual entre las preguntas. Vacío: un punto por pregunta.",
            "minimum_points": "Vacío: conserva el porcentaje de aprobación (50% al crear el quiz).",
        }
        widgets = {
            "maximum_points": forms.NumberInput(attrs={"min": "1"}),
            "minimum_points": forms.NumberInput(attrs={"min": "0"}),
            "description": forms.Textarea(attrs={"rows": 4, "data-markdown": ""}),
            "passing_score": forms.NumberInput(attrs={"min": "0", "max": "100"}),
        }
