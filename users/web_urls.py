from django.urls import path

from .web_views import (
    change_password_view,
    login_view,
    logout_view,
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
]
