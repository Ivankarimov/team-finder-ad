from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Project, ProjectMembership
from .services import (
    close_project,
    create_project,
    open_project,
    update_project,
)


@transaction.atomic
def publish_project(*, owner, title, description, status):
    if status not in (
        Project.Status.OPEN,
        Project.Status.CLOSED,
    ):
        raise ValidationError("Некорректный статус проекта.")

    project = create_project(
        owner=owner,
        title=title,
        description=description,
    )

    project = open_project(
        project=project,
        actor=owner,
    )

    if status == Project.Status.CLOSED:
        project = close_project(
            project=project,
            actor=owner,
        )

    return project


@transaction.atomic
def edit_published_project(
    *,
    project,
    actor,
    title,
    description,
    status,
):
    if status not in (
        Project.Status.OPEN,
        Project.Status.CLOSED,
    ):
        raise ValidationError("Некорректный статус проекта.")

    project = update_project(
        project=project,
        actor=actor,
        title=title,
        description=description,
    )

    if project.status == status:
        return project

    if status == Project.Status.OPEN:
        return open_project(
            project=project,
            actor=actor,
        )

    if project.status == Project.Status.DRAFT:
        project = open_project(
            project=project,
            actor=actor,
        )

    return close_project(
        project=project,
        actor=actor,
    )


@transaction.atomic
def join_project(*, project, user, role):
    if not user.is_authenticated:
        raise PermissionDenied(
            "Необходима авторизация."
        )

    project = Project.objects.select_for_update().get(
        pk=project.pk,
    )

    if project.owner_id == user.pk:
        raise ValidationError(
            "Нельзя присоединиться к собственному проекту."
        )

    if project.status != Project.Status.OPEN:
        raise ValidationError(
            "Набор участников закрыт."
        )

    if role not in ProjectMembership.Role.values:
        raise ValidationError(
            "Некорректная роль участника."
        )

    membership = (
        ProjectMembership.objects
        .select_for_update()
        .filter(
            project=project,
            user=user,
        )
        .first()
    )

    if membership is None:
        return ProjectMembership.objects.create(
            project=project,
            user=user,
            role=role,
            status=ProjectMembership.Status.ACCEPTED,
            joined_at=timezone.now(),
        )

    if membership.status == ProjectMembership.Status.ACCEPTED:
        return membership

    if membership.status == ProjectMembership.Status.PENDING:
        raise ValidationError(
            "Ваша заявка уже находится на рассмотрении."
        )

    if membership.status == ProjectMembership.Status.REJECTED:
        raise ValidationError(
            "Ваша заявка была отклонена. "
            "Необходимо повторно подать заявку."
        )

    raise ValidationError(
        "Некорректный статус участия в проекте."
    )


@transaction.atomic
def leave_project(*, project, user):
    if not user.is_authenticated:
        raise PermissionDenied(
            "Необходима авторизация."
        )

    project = Project.objects.select_for_update().get(
        pk=project.pk,
    )

    if project.owner_id == user.pk:
        raise ValidationError(
            "Автор не может покинуть собственный проект."
        )

    deleted_count, _ = ProjectMembership.objects.filter(
        project=project,
        user=user,
        status=ProjectMembership.Status.ACCEPTED,
    ).delete()

    return deleted_count > 0
