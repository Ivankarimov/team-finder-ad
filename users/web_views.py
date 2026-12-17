from django.contrib.auth import get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import (
    require_GET,
    require_http_methods,
    require_POST,
)

from core.forms import submitted_data

from .constants import SKILL_NAME_MAX_LENGTH
from .forms import LoginForm, ProfileEditForm, RegisterForm

User = get_user_model()


@require_http_methods(["GET", "POST"])
def register_view(request):
    if request.user.is_authenticated:
        return redirect("projects:list")

    form = RegisterForm(submitted_data(request))

    if form.is_valid():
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
        return redirect("projects:list")

    form = LoginForm(
        submitted_data(request),
        request=request,
    )

    next_url = request.POST.get(
        "next",
        request.GET.get("next", ""),
    )

    if form.is_valid():
        login(request, form.get_user())

        if next_url and url_has_allowed_host_and_scheme(
            url=next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(next_url)

        return redirect("projects:list")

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
    return redirect("projects:list")


@login_required
@require_http_methods(["GET", "POST"])
def change_password_view(request):
    form = PasswordChangeForm(
        user=request.user,
        data=submitted_data(request),
    )

    if form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)

        return redirect(
            "users:profile",
            user_id=user.pk,
        )

    return render(
        request,
        "users/change_password.html",
        {"form": form},
    )


@require_GET
def profile_view(request, user_id):
    profile_user = get_object_or_404(
        User.objects.filter(
            is_active=True,
        ).prefetch_related("skills"),
        pk=user_id,
    )

    is_owner = request.user.is_authenticated and request.user.pk == profile_user.pk

    projects = profile_user.owned_projects.all()

    if not is_owner:
        projects = projects.exclude(
            is_draft=True,
        )

    projects = projects.annotate(participants_count=Count("participants")).order_by("-created_at")

    return render(
        request,
        "users/user-details.html",
        {
            "profile_user": profile_user,
            "skill_name_max_length": SKILL_NAME_MAX_LENGTH,
            "projects": projects,
            "is_owner": is_owner,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def edit_profile_view(request):
    form = ProfileEditForm(
        data=submitted_data(request),
        files=request.FILES or None,
        instance=request.user,
    )

    if form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            others = User.objects.exclude(pk=request.user.pk)
            if others.filter(email__iexact=request.user.email).exists():
                form.add_error("email", "Пользователь с таким email уже существует.")
            elif request.user.phone and others.filter(phone=request.user.phone).exists():
                form.add_error("phone", "Этот номер телефона уже используется.")
            else:
                raise
        else:
            return redirect("users:profile", user_id=request.user.pk)

    return render(
        request,
        "users/edit_profile.html",
        {"form": form},
    )
