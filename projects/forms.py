from typing import ClassVar

from django import forms

from .models import Project, ProjectMembership


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = (
            "name",
            "description",
            "github_url",
            "status",
        )

        widgets: ClassVar[dict[str, forms.Widget]] = {
            "name": forms.TextInput(
                attrs={
                    "placeholder": "Введите название проекта",
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "placeholder": "Расскажите о вашем проекте",
                    "rows": 8,
                }
            ),
        }


class ProjectJoinForm(forms.Form):
    role = forms.ChoiceField(
        label="Ваша роль в проекте",
        choices=ProjectMembership.Role.choices,
        initial=ProjectMembership.Role.OTHER,
    )
