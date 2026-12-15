from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from .forms import LoginForm, RegisterForm


@require_http_methods(["GET", "POST"])
def register_view(request):
    if request.user.is_authenticated:
        return redirect("/projects/list")

    form = RegisterForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            form.add_error(
                "email",
                "Не удалось создать аккаунт. Проверьте email.",
            )
        else:
            return redirect("users:login")

    return render(
        request,
        "users/register.html",
        {"form": form},
    )


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("/projects/list")

    form = LoginForm(
        request.POST if request.method == "POST" else None,
        request=request,
    )

    next_url = request.POST.get(
        "next",
        request.GET.get("next", ""),
    )

    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())

        if next_url and url_has_allowed_host_and_scheme(
            url=next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(next_url)

        return redirect("/projects/list")

    return render(
        request,
        "users/login.html",
        {
            "form": form,
            "next": next_url,
        },
    )


@require_POST
@login_required
def logout_view(request):
    logout(request)
    return redirect("users:login")


@login_required
@require_http_methods(["GET", "POST"])
def change_password_view(request):
    form = PasswordChangeForm(
        user=request.user,
        data=request.POST if request.method == "POST" else None,
    )

    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)

        return redirect(f"/users/{user.pk}/")

    return render(
        request,
        "users/change_password.html",
        {"form": form},
    )
