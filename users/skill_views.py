import json

from django.db import transaction
from django.db.models.functions import Lower
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from .models import Skill, User


@require_GET
def skill_autocomplete_view(request):
    query = request.GET.get("q", "").strip()

    skills = Skill.objects.filter(
        name__istartswith=query,
    ).order_by(
        Lower("name"),
        "id",
    ).values(
        "id",
        "name",
    )[:10]

    return JsonResponse(
        list(skills),
        safe=False,
    )


@require_POST
@transaction.atomic
def add_skill_view(request, pk):
    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Необходима авторизация."},
            status=401,
        )

    if request.user.pk != pk:
        return JsonResponse(
            {"error": "Недостаточно прав."},
            status=403,
        )

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {"error": "Некорректный JSON."},
            status=400,
        )

    if not isinstance(data, dict):
        return JsonResponse(
            {"error": "Ожидается JSON-объект."},
            status=400,
        )

    has_skill_id = "skill_id" in data
    has_name = "name" in data

    if has_skill_id == has_name:
        return JsonResponse(
            {
                "error": (
                    "Передайте либо skill_id, либо name."
                )
            },
            status=400,
        )

    user = User.objects.select_for_update().get(pk=pk)
    created = False

    if has_skill_id:
        skill_id = data["skill_id"]

        if isinstance(skill_id, str):
            if skill_id.isascii() and skill_id.isdecimal():
                try:
                    skill_id = int(skill_id)
                except ValueError:
                    skill_id = None

        if (
            type(skill_id) is not int
            or skill_id <= 0
            or skill_id > 2**63 - 1
        ):
            return JsonResponse(
                {"error": "Некорректный ID навыка."},
                status=400,
            )

        skill = Skill.objects.filter(
            pk=skill_id,
        ).first()

        if skill is None:
            return JsonResponse(
                {"error": "Навык не найден."},
                status=404,
            )

    else:
        name = data["name"]

        if not isinstance(name, str):
            return JsonResponse(
                {"error": "Название должно быть строкой."},
                status=400,
            )

        name = name.strip()

        if not name or len(name) > 100 or "\x00" in name:
            return JsonResponse(
                {
                    "error": (
                        "Название должно содержать "
                        "от 1 до 100 символов."
                    )
                },
                status=400,
            )

        skill = Skill.objects.filter(
            name__iexact=name,
        ).order_by("id").first()

        if skill is None:
            skill, created = Skill.objects.get_or_create(
                name=name,
            )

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
def remove_skill_view(request, pk, skill_id):
    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Необходима авторизация."},
            status=401,
        )

    if request.user.pk != pk:
        return JsonResponse(
            {"error": "Недостаточно прав."},
            status=403,
        )

    user = User.objects.select_for_update().get(pk=pk)

    skill = user.skills.filter(
        pk=skill_id,
    ).first()

    if skill is None:
        return JsonResponse(
            {"error": "Навык отсутствует в профиле."},
            status=404,
        )

    user.skills.remove(skill)

    return JsonResponse(
        {
            "skill_id": skill_id,
            "removed": True,
        }
    )
