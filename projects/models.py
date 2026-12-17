from typing import ClassVar

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse

from core.constants import GITHUB_URL_MAX_LENGTH

from .constants import PROJECT_NAME_MAX_LENGTH


class Project(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"

    name = models.CharField("Название проекта", max_length=PROJECT_NAME_MAX_LENGTH)
    description = models.TextField("Описание проекта", blank=True)
    github_url = models.URLField(
        "GitHub проекта",
        blank=True,
        max_length=GITHUB_URL_MAX_LENGTH,
        validators=[RegexValidator(r"^https://github[.]com/[^\s]+$", "Введите ссылку на GitHub.")],
    )
    is_draft = models.BooleanField("Черновик", default=False)
    participants = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        verbose_name="Участники",
        through="AcceptedMembership",
        related_name="participated_projects",
        blank=True,
    )

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Автор",
        on_delete=models.CASCADE,
        related_name="owned_projects",
    )

    required_skills = models.ManyToManyField(
        "users.Skill",
        verbose_name="Необходимые навыки",
        blank=True,
        related_name="projects",
    )

    status = models.CharField(
        "Статус",
        max_length=max(map(len, Status.values)),
        choices=Status.choices,
        default=Status.OPEN,
    )

    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    updated_at = models.DateTimeField("Дата изменения", auto_now=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]
        verbose_name = "Проект"
        verbose_name_plural = "Проекты"

    def get_absolute_url(self):
        return reverse("projects:detail", kwargs={"project_id": self.pk})

    def __str__(self):
        return self.name


class ProjectMembership(models.Model):
    class Role(models.TextChoices):
        BACKEND = "BACKEND", "Backend-разработчик"
        FRONTEND = "FRONTEND", "Frontend-разработчик"
        ML_ENGINEER = "ML_ENGINEER", "ML Engineer"
        DATA_ANALYST = "DATA_ANALYST", "Data Analyst"
        DESIGNER = "DESIGNER", "Дизайнер"
        OTHER = "OTHER", "Другое"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Ожидает рассмотрения"
        ACCEPTED = "ACCEPTED", "Принята"
        REJECTED = "REJECTED", "Отклонена"

    project = models.ForeignKey(
        Project,
        verbose_name="Проект",
        on_delete=models.CASCADE,
        related_name="memberships",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Пользователь",
        on_delete=models.CASCADE,
        related_name="project_memberships",
    )

    role = models.CharField(
        "Роль",
        max_length=max(map(len, Role.values)),
        choices=Role.choices,
    )

    status = models.CharField(
        "Статус",
        max_length=max(map(len, Status.values)),
        choices=Status.choices,
        default=Status.PENDING,
    )

    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    joined_at = models.DateTimeField(
        "Дата вступления",
        null=True,
        blank=True,
    )

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["project", "user"],
                name="unique_project_membership",
            ),
        ]
        verbose_name = "Участник проекта"
        verbose_name_plural = "Участники проектов"

    def __str__(self):
        return f"{self.user} — {self.project} ({self.get_status_display()})"


class AcceptedMembership(models.Model):
    """Проекция принятых заявок для чтения через Project.participants."""

    project = models.ForeignKey(
        Project, verbose_name="Проект", related_name="+", on_delete=models.DO_NOTHING
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Участник",
        related_name="+",
        on_delete=models.DO_NOTHING,
    )

    class Meta:
        managed = False
        db_table = "projects_accepted_membership"
        verbose_name = "Принятое участие"
