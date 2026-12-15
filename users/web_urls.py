from django.urls import path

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
    path("register/", register_view, name="register"),
    path("login/", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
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
        "<int:pk>/",
        profile_view,
        name="profile",
    ),
]
