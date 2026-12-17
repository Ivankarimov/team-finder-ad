from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.db.models.functions import Lower
from django.shortcuts import render
from django.views.decorators.http import require_GET

from core.pagination import paginate

from .models import Skill

User = get_user_model()


@require_GET
def participants_view(request):
    active_skill = request.GET.get("skill", "").strip()

    participants = (
        User.objects.filter(
            is_active=True,
        )
        .only("first_name", "last_name", "avatar", "about")
        .order_by(
            "-date_joined",
            "-id",
        )
    )

    if active_skill:
        participants = participants.filter(
            skills__name__iexact=active_skill,
        ).distinct()

    all_skills = Skill.objects.order_by(
        Lower("name"),
        "id",
    ).values_list(
        "name",
        flat=True,
    )

    page_obj = paginate(request, participants)

    query_prefix = ""

    if active_skill:
        query_prefix = urlencode({"skill": active_skill}) + "&"

    return render(
        request,
        "users/participants.html",
        {
            "page_obj": page_obj,
            "all_skills": all_skills,
            "active_skill": active_skill,
            "query_prefix": query_prefix,
        },
    )
