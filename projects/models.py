from typing import ClassVar

from django.conf import settings
from django.db import models


class Project(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Черновик"
        OPEN = "OPEN", "Открыт для участников"
        CLOSED = "CLOSED", "Закрыт"

    title = models.CharField(max_length=200)
    description = models.TextField()

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="owned_projects",
    )

    required_skills = models.ManyToManyField(
        "users.Skill",
        blank=True,
        related_name="projects",
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]
        verbose_name = "Проект"
        verbose_name_plural = "Проекты"

    def __str__(self):
        return self.title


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
        on_delete=models.CASCADE,
        related_name="memberships",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="project_memberships",
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    joined_at = models.DateTimeField(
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
