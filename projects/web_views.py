from http import HTTPStatus

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import (
    require_GET,
    require_http_methods,
    require_POST,
)

from core.forms import submitted_data
from core.pagination import paginate

from .forms import ProjectForm, ProjectJoinForm
from .models import Project, ProjectMembership
from .services import (
    accept_application,
    close_project,
    get_project_members,
    open_project,
    reject_application,
)
from .web_services import (
    edit_published_project,
    join_project,
    leave_project,
    publish_project,
)


def get_visible_project(request, project_id):
    queryset = Project.objects.select_related("owner")

    if request.user.is_authenticated:
        queryset = queryset.filter(Q(owner=request.user) | ~Q(is_draft=True))
    else:
        queryset = queryset.exclude(
            is_draft=True,
        )

    return get_object_or_404(queryset, pk=project_id)


def get_owned_project(request, project_id):
    project = get_object_or_404(
        Project,
        pk=project_id,
    )

    if project.owner_id != request.user.pk:
        raise PermissionDenied("Только автор может управлять проектом.")

    return project


def render_project_details(
    request,
    project,
    *,
    join_form=None,
    error=None,
    status=HTTPStatus.OK,
):
    is_owner = request.user.is_authenticated and project.owner_id == request.user.pk

    members = list(get_project_members(project).select_related("user"))

    is_member = request.user.is_authenticated and any(
        member.user_id == request.user.pk for member in members
    )

    pending_applications = []

    if is_owner:
        pending_applications = (
            project.memberships.filter(
                status=ProjectMembership.Status.PENDING,
            )
            .select_related("user")
            .order_by("created_at")
        )

    if join_form is None:
        join_form = ProjectJoinForm()

    return render(
        request,
        "projects/project-details.html",
        {
            "project": project,
            "members": members,
            "participants_count": len(members),
            "is_owner": is_owner,
            "is_member": is_member,
            "join_form": join_form,
            "pending_applications": pending_applications,
            "error": error,
        },
        status=status,
    )


@require_GET
def home_view(request):
    return redirect("projects:list")


@require_GET
def project_list_view(request):
    projects = (
        Project.objects.exclude(
            is_draft=True,
        )
        .select_related("owner")
        .only(
            "name",
            "description",
            "is_draft",
            "status",
            "created_at",
            "owner__avatar",
            "owner__first_name",
            "owner__last_name",
        )
        .annotate(participants_count=Count("participants"))
        .order_by("-created_at", "-id")
    )

    page_obj = paginate(request, projects)

    return render(
        request,
        "projects/project_list.html",
        {
            "projects": page_obj.object_list,
            "page_obj": page_obj,
        },
    )


@require_GET
def project_detail_view(request, project_id):
    project = get_visible_project(
        request,
        project_id,
    )

    return render_project_details(
        request,
        project,
    )


@login_required
@require_http_methods(["GET", "POST"])
def project_create_view(request):
    form = ProjectForm(submitted_data(request))

    if form.is_valid():
        try:
            project = publish_project(
                owner=request.user,
                **form.cleaned_data,
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return redirect(
                "projects:detail",
                project_id=project.pk,
            )

    return render(
        request,
        "projects/create-project.html",
        {
            "form": form,
            "is_edit": False,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def project_edit_view(request, project_id):
    project = get_owned_project(
        request,
        project_id,
    )

    initial = {}

    if project.is_draft:
        initial["status"] = Project.Status.OPEN

    form = ProjectForm(
        submitted_data(request),
        instance=project,
        initial=initial,
    )

    if form.is_valid():
        try:
            project = edit_published_project(
                project=project,
                actor=request.user,
                **form.cleaned_data,
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return redirect(
                "projects:detail",
                project_id=project.pk,
            )

    return render(
        request,
        "projects/create-project.html",
        {
            "form": form,
            "project": project,
            "is_edit": True,
        },
    )


@login_required
@require_POST
def project_open_view(request, project_id):
    project = get_owned_project(
        request,
        project_id,
    )

    try:
        open_project(
            project=project,
            actor=request.user,
        )
    except ValidationError as error:
        return render_project_details(
            request,
            project,
            error=" ".join(error.messages),
            status=HTTPStatus.BAD_REQUEST,
        )

    return redirect(
        "projects:detail",
        project_id=project.pk,
    )


@login_required
@require_POST
def project_close_view(request, project_id):
    project = get_owned_project(
        request,
        project_id,
    )

    try:
        close_project(
            project=project,
            actor=request.user,
        )
    except ValidationError as error:
        return render_project_details(
            request,
            project,
            error=" ".join(error.messages),
            status=HTTPStatus.BAD_REQUEST,
        )

    return redirect(
        "projects:detail",
        project_id=project.pk,
    )


@login_required
@require_POST
def project_join_view(request, project_id):
    project = get_visible_project(
        request,
        project_id,
    )

    form = ProjectJoinForm(request.POST)

    if not form.is_valid():
        return render_project_details(
            request,
            project,
            join_form=form,
            status=HTTPStatus.BAD_REQUEST,
        )

    try:
        join_project(
            project=project,
            user=request.user,
            role=form.cleaned_data["role"],
        )
    except ValidationError as error:
        return render_project_details(
            request,
            project,
            join_form=form,
            error=" ".join(error.messages),
            status=HTTPStatus.BAD_REQUEST,
        )

    return redirect(
        "projects:detail",
        project_id=project.pk,
    )


@login_required
@require_POST
def project_leave_view(request, project_id):
    project = get_visible_project(
        request,
        project_id,
    )

    try:
        leave_project(
            project=project,
            user=request.user,
        )
    except ValidationError as error:
        return render_project_details(
            request,
            project,
            error=" ".join(error.messages),
            status=HTTPStatus.BAD_REQUEST,
        )

    return redirect(
        "projects:detail",
        project_id=project.pk,
    )


@login_required
@require_POST
def application_accept_view(request, project_id, membership_id):
    project = get_owned_project(
        request,
        project_id,
    )

    membership = get_object_or_404(
        ProjectMembership,
        pk=membership_id,
        project=project,
    )

    try:
        accept_application(
            membership=membership,
            actor=request.user,
        )
    except ValidationError as error:
        return render_project_details(
            request,
            project,
            error=" ".join(error.messages),
            status=HTTPStatus.BAD_REQUEST,
        )

    return redirect(
        "projects:detail",
        project_id=project.pk,
    )


@login_required
@require_POST
def application_reject_view(request, project_id, membership_id):
    project = get_owned_project(
        request,
        project_id,
    )

    membership = get_object_or_404(
        ProjectMembership,
        pk=membership_id,
        project=project,
    )

    try:
        reject_application(
            membership=membership,
            actor=request.user,
        )
    except ValidationError as error:
        return render_project_details(
            request,
            project,
            error=" ".join(error.messages),
            status=HTTPStatus.BAD_REQUEST,
        )

    return redirect(
        "projects:detail",
        project_id=project.pk,
    )
