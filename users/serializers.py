from rest_framework import serializers

from .models import User, Skill
from .validators import validate_profile_phone


class PublicUserSerializer(serializers.ModelSerializer):
    skills = serializers.StringRelatedField(
        many=True,
        read_only=True,
    )

    class Meta:
        model = User
        fields = (
            "id",
            "first_name",
            "last_name",
            "about",
            "github_url",
            "avatar",
            "skills",
            "date_joined",
        )
        read_only_fields = fields


class UserProfileSerializer(serializers.ModelSerializer):
    skills = serializers.StringRelatedField(
        many=True,
        read_only=True,
    )

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "about",
            "phone",
            "github_url",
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

    def validate_phone(self, value):
        return validate_profile_phone(value, self.instance)

    def validate_avatar(self, avatar):
        if avatar and avatar.size > 5 * 1024 * 1024:
            raise serializers.ValidationError(
                "Размер изображения не должен превышать 5 МБ."
            )

        return avatar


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
