from rest_framework import serializers

from .models import User, Skill


class PublicUserSerializer(serializers.ModelSerializer):
    skills = serializers.StringRelatedField(many=True, read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "first_name",
            "last_name",
            "avatar",
            "skills",
            "date_joined",
        )
        read_only_fields = fields


class UserProfileSerializer(serializers.ModelSerializer):
    skills = serializers.StringRelatedField(many=True, read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "phone",
            "avatar",
            "skills",
            "date_joined",
        )
        read_only_fields = (
            "id",
            "email",
            "skills",
            "date_joined",
        )


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ("id", "name")
        read_only_fields = fields


class UserSkillsSerializer(serializers.ModelSerializer):
    skills = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Skill.objects.all(),
    )

    class Meta:
        model = User
        fields = ("skills",)
