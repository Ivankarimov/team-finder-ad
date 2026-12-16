from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Skill

User = get_user_model()


class ParticipantsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.python = Skill.objects.create(name="Python")
        cls.django = Skill.objects.create(name="Django")
        cls.cpp = Skill.objects.create(name="C++")

        cls.user = User.objects.create_user(
            email="ivan@example.com",
            first_name="Ivan",
            last_name="Ivanov",
        )

        cls.other_user = User.objects.create_user(
            email="petr@example.com",
            first_name="Petr",
            last_name="Petrov",
        )

        cls.inactive_user = User.objects.create_user(
            email="inactive@example.com",
            first_name="Inactive",
            last_name="User",
            is_active=False,
        )

        cls.user.skills.add(cls.python, cls.cpp)
        cls.other_user.skills.add(cls.django)
        cls.inactive_user.skills.add(cls.python)

    def test_name_links_to_profile(self):
        response = self.client.get(self.url)
        profile = reverse("users:profile", args=[self.user.pk])
        self.assertContains(response, f'<a href="{profile}">Ivan Ivanov</a>', html=True)

    def setUp(self):
        self.url = reverse("users:participants")

    def create_participants(self, count, skill=None):
        users = User.objects.bulk_create(
            [
                User(
                    email=f"participant{i}@example.com",
                    first_name=f"Participant{i}",
                    last_name="Test",
                    is_active=True,
                )
                for i in range(count)
            ]
        )

        if skill:
            for user in users:
                user.skills.add(skill)

        return users

    def test_participants_page_for_guest(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        self.assertTemplateUsed(
            response,
            "users/participants.html",
        )

    def test_participants_page_for_authenticated_user(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

    def test_only_active_users_are_displayed(self):
        response = self.client.get(self.url)

        participants = list(
            response.context["page_obj"].object_list
        )

        self.assertIn(self.user, participants)
        self.assertIn(self.other_user, participants)
        self.assertNotIn(
            self.inactive_user,
            participants,
        )

    def test_participants_ordering(self):
        response = self.client.get(self.url)

        participants = list(
            response.context["page_obj"].object_list
        )

        self.assertEqual(
            participants,
            [self.other_user, self.user],
        )

    def test_filter_by_skill(self):
        response = self.client.get(
            self.url,
            {"skill": "Python"},
        )

        participants = list(
            response.context["page_obj"].object_list
        )

        self.assertEqual(participants, [self.user])

        self.assertEqual(
            response.context["active_skill"],
            "Python",
        )

    def test_filter_case_insensitive(self):
        response = self.client.get(
            self.url,
            {"skill": "python"},
        )

        participants = list(
            response.context["page_obj"].object_list
        )

        self.assertEqual(participants, [self.user])

    def test_filter_unknown_skill(self):
        response = self.client.get(
            self.url,
            {"skill": "UnknownSkill"},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context["page_obj"].paginator.count,
            0,
        )

    def test_filter_special_characters(self):
        response = self.client.get(
            self.url,
            {"skill": "C++"},
        )

        participants = list(
            response.context["page_obj"].object_list
        )

        self.assertEqual(participants, [self.user])

        self.assertEqual(
            response.context["query_prefix"],
            "skill=C%2B%2B&",
        )

    def test_all_skills_are_sorted(self):
        response = self.client.get(self.url)

        self.assertEqual(
            list(response.context["all_skills"]),
            ["C++", "Django", "Python"],
        )

    def test_active_filter_highlighted(self):
        response = self.client.get(
            self.url,
            {"skill": "Python"},
        )

        self.assertContains(
            response,
            'class="filter-chip active"',
        )

    def test_filter_reset_button(self):
        response = self.client.get(
            self.url,
            {"skill": "Python"},
        )

        self.assertContains(
            response,
            'class="filter-reset"',
        )

    def test_no_reset_button_without_filter(self):
        response = self.client.get(self.url)

        self.assertNotContains(
            response,
            'class="filter-reset"',
        )

    def test_pagination_page_size(self):
        self.create_participants(15)

        response = self.client.get(self.url)

        page_obj = response.context["page_obj"]

        self.assertEqual(len(page_obj.object_list), 12)
        self.assertEqual(page_obj.paginator.count, 17)
        self.assertEqual(page_obj.paginator.num_pages, 2)
        self.assertTrue(page_obj.has_next())

    def test_second_page(self):
        self.create_participants(15)

        response = self.client.get(
            self.url,
            {"page": 2},
        )

        page_obj = response.context["page_obj"]

        self.assertEqual(page_obj.number, 2)
        self.assertEqual(len(page_obj.object_list), 5)
        self.assertTrue(page_obj.has_previous())

    def test_pagination_preserves_skill_filter(self):
        self.create_participants(
            15,
            skill=self.python,
        )

        response = self.client.get(
            self.url,
            {
                "skill": "Python",
                "page": 2,
            },
        )

        page_obj = response.context["page_obj"]

        self.assertEqual(page_obj.number, 2)
        self.assertEqual(page_obj.paginator.count, 16)
        self.assertEqual(len(page_obj.object_list), 4)

        self.assertEqual(
            response.context["query_prefix"],
            "skill=Python&",
        )

        for participant in page_obj:
            self.assertTrue(
                participant.skills.filter(
                    pk=self.python.pk
                ).exists()
            )

    def test_pagination_links_preserve_filter(self):
        self.create_participants(
            15,
            skill=self.python,
        )

        response = self.client.get(
            self.url,
            {"skill": "Python"},
        )

        self.assertContains(
            response,
            "?skill=Python&amp;page=2",
        )

    def test_invalid_page_number(self):
        response = self.client.get(
            self.url,
            {"page": "invalid"},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context["page_obj"].number,
            1,
        )

    def test_out_of_range_page_number(self):
        self.create_participants(15)

        response = self.client.get(
            self.url,
            {"page": 999},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context["page_obj"].number,
            2,
        )

    def test_participant_profile_link(self):
        response = self.client.get(self.url)

        profile_url = reverse(
            "users:profile",
            kwargs={"pk": self.user.pk},
        )

        self.assertContains(
            response,
            f'href="{profile_url}"',
        )
