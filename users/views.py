from django.db.models import Q

from rest_framework import serializers
from rest_framework.generics import (
    RetrieveUpdateAPIView,
    RetrieveAPIView,
    ListAPIView,
    UpdateAPIView,
)
from rest_framework.permissions import AllowAny, IsAuthenticated

from core.pagination import StandardResultsSetPagination

from .models import User, Skill
from .serializers import (
    PublicUserSerializer,
    UserProfileSerializer,
    SkillSerializer,
    UserSkillsSerializer,
)


class MyProfileView(RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class PublicProfileView(RetrieveAPIView):
    queryset = User.objects.filter(
        is_active=True,
    ).prefetch_related("skills")

    serializer_class = PublicUserSerializer
    permission_classes = [AllowAny]


class UserSearchView(ListAPIView):
    serializer_class = PublicUserSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        queryset = User.objects.filter(
            is_active=True,
        ).only(
            "first_name", "last_name", "about", "github_url", "avatar", "date_joined",
        ).prefetch_related("skills")

        search = self.request.query_params.get("search", "").strip()

        if search:
            queryset = queryset.filter(
                Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
            )

        skills_param = self.request.query_params.get("skills")

        if skills_param is not None:
            try:
                skill_ids = [
                    int(skill_id)
                    for skill_id in skills_param.split(",")
                ]

                if not skill_ids or any(
                    skill_id <= 0 for skill_id in skill_ids
                ):
                    raise ValueError

            except ValueError:
                raise serializers.ValidationError(
                    {
                        "skills": (
                            "Укажите положительные ID навыков "
                            "через запятую."
                        )
                    }
                )

            existing_ids = set(
                Skill.objects.filter(
                    id__in=skill_ids,
                ).values_list("id", flat=True)
            )

            if existing_ids != set(skill_ids):
                raise serializers.ValidationError(
                    {
                        "skills": (
                            "Один или несколько указанных "
                            "навыков не существуют."
                        )
                    }
                )

            queryset = queryset.filter(
                skills__id__in=skill_ids,
            )

        return queryset.distinct()


class SkillListView(ListAPIView):
    queryset = Skill.objects.all()
    serializer_class = SkillSerializer
    permission_classes = [IsAuthenticated]


class UserSkillsView(UpdateAPIView):
    serializer_class = UserSkillsSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user
