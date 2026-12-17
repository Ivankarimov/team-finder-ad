from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from projects.models import Project
from users.models import Skill

User = get_user_model()


class Command(BaseCommand):
    help = "Добавить три демонстрационных профиля с проектами без изменения существующих."

    @transaction.atomic
    def handle(self, *args, **options):
        profiles = (
            ("Анна", "Волкова", "Python", "Карта веломаршрутов", "Собираем маршруты по городу."),
            ("Илья", "Петров", "Django", "Книжный клуб", "Обсуждаем книги и выбираем следующую."),
            (
                "Мария",
                "Соколова",
                "Figma",
                "Обмен растениями",
                "Помогаем найти растения у соседей.",
            ),
        )
        created = 0
        for index, (first, last, skill_name, name, description) in enumerate(profiles, start=1):
            email = f"team-finder-demo-{index}@example.invalid"
            if User.objects.filter(email__iexact=email).exists():
                continue
            user = User.objects.create_user(email=email, first_name=first, last_name=last)
            skill, _ = Skill.get_or_create_by_name(skill_name)
            user.skills.add(skill)
            Project.objects.create(
                owner=user, name=name, description=description, status=Project.Status.OPEN
            )
            created += 1
        self.stdout.write(f"Создано демопрофилей с проектами: {created}.")
