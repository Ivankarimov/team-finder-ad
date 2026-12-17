import json
from http import HTTPStatus

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models.functions import Lower
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from . import constants
from .models import Skill

User = get_user_model()


@require_GET
def skill_autocomplete_view(request):
    query = request.GET.get("q", "").strip()

    skills = (
        Skill.objects.filter(
            name__istartswith=query,
        )
        .order_by(
            Lower("name"),
            "id",
        )
        .values(
            "id",
            "name",
        )[: constants.AUTOCOMPLETE_LIMIT]
    )

    return JsonResponse(
        list(skills),
        safe=False,
    )


@require_POST
@transaction.atomic
def add_skill_view(request, user_id):
    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Необходима авторизация."},
            status=HTTPStatus.UNAUTHORIZED,
        )

    if request.user.pk != user_id:
        return JsonResponse(
            {"error": "Недостаточно прав."},
            status=HTTPStatus.FORBIDDEN,
        )

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {"error": "Некорректный JSON."},
            status=HTTPStatus.BAD_REQUEST,
        )

    if not isinstance(data, dict):
        return JsonResponse(
            {"error": "Ожидается JSON-объект."},
            status=HTTPStatus.BAD_REQUEST,
        )

    has_skill_id = "skill_id" in data
    has_name = "name" in data

    if has_skill_id == has_name:
        return JsonResponse(
            {"error": ("Передайте либо skill_id, либо name.")},
            status=HTTPStatus.BAD_REQUEST,
        )

    user = User.objects.select_for_update().get(pk=user_id)
    created = False

    if has_skill_id:
        skill_id = data["skill_id"]

        if isinstance(skill_id, str) and skill_id.isascii() and skill_id.isdecimal():
            try:
                skill_id = int(skill_id)
            except ValueError:
                skill_id = None

        if type(skill_id) is not int or skill_id <= 0 or skill_id > 2**63 - 1:
            return JsonResponse(
                {"error": "Некорректный ID навыка."},
                status=HTTPStatus.BAD_REQUEST,
            )

        skill = Skill.objects.filter(
            pk=skill_id,
        ).first()

        if skill is None:
            return JsonResponse(
                {"error": "Навык не найден."},
                status=HTTPStatus.NOT_FOUND,
            )

    else:
        name = data["name"]

        if not isinstance(name, str):
            return JsonResponse(
                {"error": "Название должно быть строкой."},
                status=HTTPStatus.BAD_REQUEST,
            )

        name = name.strip()

        if not name or len(name) > constants.SKILL_NAME_MAX_LENGTH or "\x00" in name:
            return JsonResponse(
                {
                    "error": (
                        "Название должно содержать от 1 до "
                        f"{constants.SKILL_NAME_MAX_LENGTH} символов."
                    )
                },
                status=HTTPStatus.BAD_REQUEST,
            )

        skill, created = Skill.get_or_create_by_name(name)

    added = not user.skills.filter(
        pk=skill.pk,
    ).exists()

    if added:
        user.skills.add(skill)

    return JsonResponse(
        {
            "id": skill.pk,
            "skill_id": skill.pk,
            "name": skill.name,
            "created": created,
            "added": added,
        }
    )


@require_POST
@transaction.atomic
def remove_skill_view(request, user_id, skill_id):
    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Необходима авторизация."},
            status=HTTPStatus.UNAUTHORIZED,
        )

    if request.user.pk != user_id:
        return JsonResponse(
            {"error": "Недостаточно прав."},
            status=HTTPStatus.FORBIDDEN,
        )

    user = User.objects.select_for_update().get(pk=user_id)

    skill = user.skills.filter(
        pk=skill_id,
    ).first()

    if skill is None:
        return JsonResponse(
            {"error": "Навык отсутствует в профиле."},
            status=HTTPStatus.NOT_FOUND,
        )

    user.skills.remove(skill)

    return JsonResponse(
        {
            "skill_id": skill_id,
            "removed": True,
        }
    )
