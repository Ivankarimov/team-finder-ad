from django.urls import path

from .web_views import (
    application_accept_view,
    application_reject_view,
    project_close_view,
    project_create_view,
    project_detail_view,
    project_edit_view,
    project_join_view,
    project_leave_view,
    project_list_view,
    project_open_view,
)

app_name = "projects"

urlpatterns = [
    path(
        "list",
        project_list_view,
        name="list",
    ),
    path(
        "create-project",
        project_create_view,
        name="create",
    ),
    path(
        "<int:project_id>",
        project_detail_view,
        name="detail",
    ),
    path(
        "<int:project_id>/edit",
        project_edit_view,
        name="edit",
    ),
    path(
        "<int:project_id>/open/",
        project_open_view,
        name="open",
    ),
    path(
        "<int:project_id>/close/",
        project_close_view,
        name="close",
    ),
    path(
        "<int:project_id>/join/",
        project_join_view,
        name="join",
    ),
    path(
        "<int:project_id>/leave/",
        project_leave_view,
        name="leave",
    ),
    path(
        "<int:project_id>/applications/<int:membership_id>/accept/",
        application_accept_view,
        name="application-accept",
    ),
    path(
        "<int:project_id>/applications/<int:membership_id>/reject/",
        application_reject_view,
        name="application-reject",
    ),
]
