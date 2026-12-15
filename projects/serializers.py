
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
        fields = [
            "id",
            "title",
            "description",
            "owner",
            "required_skills",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "owner",
            "status",
            "created_at",
            "updated_at",
        ]


class ProjectMembershipSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectMembership
        fields = [
            "id",
            "project",
            "user",
            "role",
            "status",
            "created_at",
            "joined_at",
        ]
        read_only_fields = fields


class ApplyToProjectSerializer(serializers.Serializer):
    role = serializers.ChoiceField(
        choices=ProjectMembership.Role.choices,
    )

