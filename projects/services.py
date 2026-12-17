from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Project, ProjectMembership

_UNSET = object()


def _get_locked_project(project):
    """Получает проект с блокировкой строки в БД."""
    return Project.objects.select_for_update().get(pk=project.pk)


def _check_owner(project, actor):
    """Проверяет, является ли пользователь владельцем проекта."""
    if project.owner_id != actor.pk:
        raise PermissionDenied("Только владелец проекта может выполнить эту операцию.")


# ---------------------------------------------------------------------
# Project operations
# ---------------------------------------------------------------------


@transaction.atomic
def create_project(*, owner, name, description="", github_url="", required_skills=None):
    """Создаёт новый проект как приватный черновик."""
    project = Project.objects.create(
        owner=owner,
        name=name,
        github_url=github_url,
        is_draft=True,
        status=Project.Status.CLOSED,
        description=description,
    )

    if required_skills is not None:
        project.required_skills.set(required_skills)

    return project


@transaction.atomic
def update_project(
    *,
    project,
    actor,
    name=_UNSET,
    github_url=_UNSET,
    description=_UNSET,
    required_skills=_UNSET,
):
    """Изменяет данные проекта. Доступно только владельцу."""
    project = _get_locked_project(project)
    _check_owner(project, actor)

    update_fields = []

    if name is not _UNSET:
        project.name = name
        update_fields.append("name")

    if github_url is not _UNSET:
        project.github_url = github_url
        update_fields.append("github_url")

    if description is not _UNSET:
        project.description = description
        update_fields.append("description")

    if update_fields:
        project.save(update_fields=update_fields + ["updated_at"])

    if required_skills is not _UNSET:
        project.required_skills.set(required_skills)

    return project


@transaction.atomic
def open_project(*, project, actor):
    """Открывает набор участников."""
    project = _get_locked_project(project)
    _check_owner(project, actor)

    if not project.is_draft and project.status == Project.Status.OPEN:
        raise ValidationError("Проект уже открыт.")

    project.is_draft = False
    project.status = Project.Status.OPEN
    project.save(update_fields=["status", "is_draft", "updated_at"])

    return project


@transaction.atomic
def close_project(*, project, actor):
    """Закрывает набор участников."""
    project = _get_locked_project(project)
    _check_owner(project, actor)

    if project.is_draft or project.status != Project.Status.OPEN:
        raise ValidationError("Можно закрыть только открытый проект.")

    project.status = Project.Status.CLOSED
    project.save(update_fields=["status", "is_draft", "updated_at"])

    return project


# ---------------------------------------------------------------------
# Application operations
# ---------------------------------------------------------------------


@transaction.atomic
def apply_to_project(*, project, user, role):
    """Подаёт заявку на участие в проекте."""

    project = _get_locked_project(project)

    if project.is_draft or project.status != Project.Status.OPEN:
        raise ValidationError("В проект закрыт набор участников.")

    if project.owner_id == user.pk:
        raise ValidationError("Нельзя подать заявку на собственный проект.")

    if role not in ProjectMembership.Role.values:
        raise ValidationError("Указана некорректная профессиональная роль.")

    membership = (
        ProjectMembership.objects.select_for_update().filter(project=project, user=user).first()
    )

    if membership is None:
        return ProjectMembership.objects.create(
            project=project,
            user=user,
            role=role,
        )

    if membership.status == ProjectMembership.Status.PENDING:
        raise ValidationError("Заявка уже находится на рассмотрении.")

    if membership.status == ProjectMembership.Status.ACCEPTED:
        raise ValidationError("Вы уже являетесь участником проекта.")

    # Повторная подача после отклонения.
    membership.role = role
    membership.status = ProjectMembership.Status.PENDING
    membership.created_at = timezone.now()
    membership.joined_at = None

    membership.save(
        update_fields=[
            "role",
            "status",
            "created_at",
            "joined_at",
        ]
    )

    return membership


@transaction.atomic
def accept_application(*, membership, actor):
    """Принимает заявку. Доступно только владельцу проекта."""

    project = _get_locked_project(membership.project)

    _check_owner(project, actor)

    membership = ProjectMembership.objects.select_for_update().get(
        pk=membership.pk, project=project
    )

    if membership.status != ProjectMembership.Status.PENDING:
        raise ValidationError("Можно принять только ожидающую заявку.")

    membership.status = ProjectMembership.Status.ACCEPTED
    membership.joined_at = timezone.now()

    membership.save(update_fields=["status", "joined_at"])

    return membership


@transaction.atomic
def reject_application(*, membership, actor):
    """Отклоняет заявку. Доступно только владельцу проекта."""

    project = _get_locked_project(membership.project)

    _check_owner(project, actor)

    membership = ProjectMembership.objects.select_for_update().get(
        pk=membership.pk, project=project
    )

    if membership.status != ProjectMembership.Status.PENDING:
        raise ValidationError("Можно отклонить только ожидающую заявку.")

    membership.status = ProjectMembership.Status.REJECTED
    membership.joined_at = None

    membership.save(update_fields=["status", "joined_at"])

    return membership


def get_project_members(project):
    """Возвращает принятых участников проекта."""
    return ProjectMembership.objects.filter(
        project=project,
        status=ProjectMembership.Status.ACCEPTED,
    ).order_by("joined_at")
