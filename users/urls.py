from django.urls import path

from .views import (
    MyProfileView,
    PublicProfileView,
    SkillListView,
    UserSkillsView,
    UserSearchView,
)


urlpatterns = [
    path("", UserSearchView.as_view(), name="user-list"),
    path("me/", MyProfileView.as_view(), name="my-profile"),
    path("me/skills/", UserSkillsView.as_view(), name="my-skills"),
    path("<int:pk>/", PublicProfileView.as_view(), name="public-profile"),
    path("skills/", SkillListView.as_view(), name="skill-list"),
]
