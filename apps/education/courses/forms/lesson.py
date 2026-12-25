from django import forms

from apps.education.courses.models import Lesson


class LessonForm(forms.ModelForm):
    experience_points = forms.IntegerField(
        min_value=0, max_value=10000, required=False, initial=10
    )

    def clean_experience_points(self):
        value = self.cleaned_data.get("experience_points")
        return value if value is not None else self.instance.experience_points

    class Meta:
        model = Lesson
        fields = ["title", "description", "is_published", "experience_points"]
