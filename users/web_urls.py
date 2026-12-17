from django.urls import path

from .participant_views import participants_view
from .skill_views import (
    add_skill_view,
    remove_skill_view,
    skill_autocomplete_view,
)
from .web_views import (
    change_password_view,
    edit_profile_view,
    login_view,
    logout_view,
    profile_view,
    register_view,
)

app_name = "users"

urlpatterns = [
    path(
        "register/",
        register_view,
        name="register",
    ),
    path(
        "login/",
        login_view,
        name="login",
    ),
    path(
        "logout/",
        logout_view,
        name="logout",
    ),
    path(
        "change-password/",
        change_password_view,
        name="change-password",
    ),
    path(
        "edit-profile/",
        edit_profile_view,
        name="edit-profile",
    ),
    path(
        "list",
        participants_view,
        name="participants",
    ),
    path(
        "skills/",
        skill_autocomplete_view,
        name="skill-autocomplete",
    ),
    path(
        "<int:user_id>/skills/add/",
        add_skill_view,
        name="skill-add",
    ),
    path(
        "<int:user_id>/skills/<int:skill_id>/remove/",
        remove_skill_view,
        name="skill-remove",
    ),
    path(
        "<int:user_id>/",
        profile_view,
        name="profile",
    ),
]
