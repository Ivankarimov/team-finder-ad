from rest_framework import serializers

from users.models import Skill

from .models import Project, ProjectMembership


class ProjectSerializer(serializers.ModelSerializer):
    required_skills = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Skill.objects.all(),
        required=False,
    )

    class Meta:
        model = Project
        fields = (
            "id",
            "name",
            "description",
            "github_url",
            "is_draft",
            "owner",
            "required_skills",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("owner", "status", "is_draft")


class ProjectMembershipSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectMembership
        fields = (
            "id",
            "project",
            "user",
            "role",
            "status",
            "created_at",
            "joined_at",
        )
        read_only_fields = ("project", "user", "role", "status", "joined_at")


class ApplyToProjectSerializer(serializers.Serializer):
    role = serializers.ChoiceField(
        choices=ProjectMembership.Role.choices,
    )
