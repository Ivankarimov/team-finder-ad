from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.pagination import StandardResultsSetPagination

from .models import Project, ProjectMembership
from .serializers import (
    ApplyToProjectSerializer,
    ProjectMembershipSerializer,
    ProjectSerializer,
)
from .services import (
    accept_application,
    apply_to_project,
    close_project,
    create_project,
    get_project_members,
    open_project,
    reject_application,
    update_project,
)
from .web_services import join_project, leave_project


def execute_service(service, **kwargs):
    try:
        return service(**kwargs)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(exc.messages) from exc
    except DjangoPermissionDenied as exc:
        raise PermissionDenied(str(exc)) from exc


def get_visible_projects(user):
    return Project.objects.filter(
        Q(owner=user)
        | ~Q(status=Project.Status.DRAFT)
    )


def get_visible_project(user, pk):
    return get_object_or_404(
        get_visible_projects(user),
        pk=pk,
    )


def get_visible_membership(user, pk):
    return get_object_or_404(
        ProjectMembership.objects
        .select_related("project")
        .filter(
            project__in=get_visible_projects(user),
        ),
        pk=pk,
    )


class ProjectListCreateView(APIView):
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get(self, request):
        projects = (
            get_visible_projects(request.user)
            .prefetch_related("required_skills")
            .order_by("-created_at", "-id")
        )

        search = request.query_params.get("search")

        if search:
            projects = projects.filter(
                title__icontains=search.strip()
            )

        project_status = request.query_params.get("status")

        if project_status:
            if project_status not in Project.Status.values:
                raise serializers.ValidationError({
                    "status": "Недопустимый статус проекта."
                })

            projects = projects.filter(
                status=project_status
            )

        skills = request.query_params.get("skills")

        if skills:
            try:
                skill_ids = [
                    int(skill_id)
                    for skill_id in skills.split(",")
                ]

                if (
                    not skill_ids
                    or any(skill_id <= 0 for skill_id in skill_ids)
                ):
                    raise ValueError

            except ValueError as exc:
                raise serializers.ValidationError({
                    "skills": "Укажите ID навыков через запятую."
                }) from exc

            projects = projects.filter(
                required_skills__id__in=skill_ids
            ).distinct()

        paginator = self.pagination_class()

        page = paginator.paginate_queryset(
            projects,
            request,
            view=self,
        )

        serializer = ProjectSerializer(
            page,
            many=True,
        )

        return paginator.get_paginated_response(
            serializer.data
        )

    def post(self, request):
        serializer = ProjectSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        project = execute_service(
            create_project,
            owner=request.user,
            **serializer.validated_data,
        )

        return Response(
            ProjectSerializer(project).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_queryset(self, user):
        return (
            get_visible_projects(user)
            .prefetch_related("required_skills")
        )

    def get_object(self, request, pk):
        return get_object_or_404(
            self.get_queryset(request.user),
            pk=pk,
        )

    def get(self, request, pk):
        project = self.get_object(
            request,
            pk,
        )

        return Response(
            ProjectSerializer(project).data
        )

    def put(self, request, pk):
        return self.update(request, pk)

    def patch(self, request, pk):
        return self.update(request, pk)

    def update(self, request, pk):
        project = self.get_object(
            request,
            pk,
        )

        serializer = ProjectSerializer(
            project,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(
            raise_exception=True
        )

        project = execute_service(
            update_project,
            project=project,
            actor=request.user,
            **serializer.validated_data,
        )

        project.refresh_from_db()

        return Response(
            ProjectSerializer(project).data
        )


class ProjectOpenView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        project = get_visible_project(
            request.user,
            pk,
        )

        project = execute_service(
            open_project,
            project=project,
            actor=request.user,
        )

        return Response(
            ProjectSerializer(project).data
        )


class ProjectCloseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        project = get_visible_project(
            request.user,
            pk,
        )

        project = execute_service(
            close_project,
            project=project,
            actor=request.user,
        )

        return Response(
            ProjectSerializer(project).data
        )


class ProjectApplyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        project = get_visible_project(
            request.user,
            pk,
        )

        serializer = ApplyToProjectSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        membership = execute_service(
            apply_to_project,
            project=project,
            user=request.user,
            **serializer.validated_data,
        )

        return Response(
            ProjectMembershipSerializer(membership).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectJoinView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        project = get_visible_project(
            request.user,
            pk,
        )

        serializer = ApplyToProjectSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        membership = execute_service(
            join_project,
            project=project,
            user=request.user,
            **serializer.validated_data,
        )

        return Response(
            ProjectMembershipSerializer(membership).data,
            status=status.HTTP_200_OK,
        )


class ProjectLeaveView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        project = get_visible_project(
            request.user,
            pk,
        )

        execute_service(
            leave_project,
            project=project,
            user=request.user,
        )

        return Response(
            status=status.HTTP_204_NO_CONTENT,
        )


class ProjectMembersView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        project = get_visible_project(
            request.user,
            pk,
        )

        memberships = get_project_members(project)

        serializer = ProjectMembershipSerializer(
            memberships,
            many=True,
        )

        return Response(serializer.data)


class MembershipAcceptView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        membership = get_visible_membership(
            request.user,
            pk,
        )

        membership = execute_service(
            accept_application,
            membership=membership,
            actor=request.user,
        )

        return Response(
            ProjectMembershipSerializer(membership).data
        )


class MembershipRejectView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        membership = get_visible_membership(
            request.user,
            pk,
        )

        membership = execute_service(
            reject_application,
            membership=membership,
            actor=request.user,
        )

        return Response(
            ProjectMembershipSerializer(membership).data
        )
