from django.urls import path

from .views import (
    MyProfileView,
    PublicProfileView,
    SkillListView,
    UserSearchView,
    UserSkillsView,
)

urlpatterns = [
    path("", UserSearchView.as_view(), name="user-list"),
    path("me/", MyProfileView.as_view(), name="my-profile"),
    path("me/skills/", UserSkillsView.as_view(), name="my-skills"),
    path("<int:user_id>/", PublicProfileView.as_view(), name="public-profile"),
    path("skills/", SkillListView.as_view(), name="skill-list"),
]
