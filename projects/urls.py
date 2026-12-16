from django.urls import path

from .views import (
    MembershipAcceptView,
    MembershipRejectView,
    ProjectApplyView,
    ProjectCloseView,
    ProjectDetailView,
    ProjectJoinView,
    ProjectLeaveView,
    ProjectListCreateView,
    ProjectMembersView,
    ProjectOpenView,
)


urlpatterns = [
    path(
        "projects/",
        ProjectListCreateView.as_view(),
        name="project-list-create",
    ),
    path(
        "projects/<int:pk>/",
        ProjectDetailView.as_view(),
        name="project-detail",
    ),
    path(
        "projects/<int:pk>/open/",
        ProjectOpenView.as_view(),
        name="project-open",
    ),
    path(
        "projects/<int:pk>/close/",
        ProjectCloseView.as_view(),
        name="project-close",
    ),
    path(
        "projects/<int:pk>/apply/",
        ProjectApplyView.as_view(),
        name="project-apply",
    ),
    path(
        "projects/<int:pk>/join/",
        ProjectJoinView.as_view(),
        name="project-join",
    ),
    path(
        "projects/<int:pk>/leave/",
        ProjectLeaveView.as_view(),
        name="project-leave",
    ),
    path(
        "projects/<int:pk>/members/",
        ProjectMembersView.as_view(),
        name="project-members",
    ),
    path(
        "memberships/<int:pk>/accept/",
        MembershipAcceptView.as_view(),
        name="membership-accept",
    ),
    path(
        "memberships/<int:pk>/reject/",
        MembershipRejectView.as_view(),
        name="membership-reject",
    ),
]
