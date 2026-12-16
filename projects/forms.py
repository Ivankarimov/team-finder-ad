from typing import ClassVar

from django import forms

from .models import Project, ProjectMembership


class ProjectForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["description"].required = False

    status = forms.ChoiceField(
        label="Статус проекта",
        choices=[
            (Project.Status.OPEN, "Открыт"),
            (Project.Status.CLOSED, "Закрыт"),
        ],
        initial=Project.Status.OPEN,
    )

    class Meta:
        model = Project
        fields = (
            "title",
            "description",
            "status",
        )

        labels: ClassVar[dict[str, str]] = {
            "title": "Название проекта",
            "description": "Описание проекта",
        }

        widgets: ClassVar[dict[str, forms.Widget]] = {
            "title": forms.TextInput(
                attrs={
                    "placeholder": "Введите название проекта",
                    "maxlength": 200,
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
