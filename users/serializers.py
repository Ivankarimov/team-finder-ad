from django.contrib.auth import get_user_model
from rest_framework import serializers

from . import constants
from .models import Skill
from .validators import validate_profile_phone

User = get_user_model()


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
        read_only_fields = ("first_name", "last_name", "about", "github_url", "avatar")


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
        read_only_fields = ("email",)

    def validate_phone(self, value):
        return validate_profile_phone(value, self.instance)

    def validate_avatar(self, avatar):
        if avatar and avatar.size > constants.AVATAR_MAX_BYTES:
            raise serializers.ValidationError("Размер изображения не должен превышать 5 МБ.")

        return avatar


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ("id", "name")
        read_only_fields = ("name",)


class UserSkillsSerializer(serializers.ModelSerializer):
    skills = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Skill.objects.all(),
    )

    class Meta:
        model = User
        fields = ("skills",)
