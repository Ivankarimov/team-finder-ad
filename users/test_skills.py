import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import Skill

User = get_user_model()


class UserSkillsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            email="skills@example.com",
            password="SecurePass!2026",
            first_name="Ivan",
            last_name="Ivanov",
        )

        cls.other_user = User.objects.create_user(
            email="other@example.com",
            password="SecurePass!2026",
            first_name="Petr",
            last_name="Petrov",
        )

        cls.python = Skill.objects.create(name="Python")
        cls.django = Skill.objects.create(name="Django")
        cls.pytest = Skill.objects.create(name="Pytest")

    def setUp(self):
        self.autocomplete_url = reverse(
            "users:skill-autocomplete"
        )

        self.add_url = reverse(
            "users:skill-add",
            kwargs={"pk": self.user.pk},
        )

        self.remove_url = reverse(
            "users:skill-remove",
            kwargs={
                "pk": self.user.pk,
                "skill_id": self.python.pk,
            },
        )

    def post_json(self, url, data):
        return self.client.post(
            url,
            data=json.dumps(data),
            content_type="application/json",
        )

    def test_autocomplete_by_prefix(self):
        response = self.client.get(
            self.autocomplete_url,
            {"q": "py"},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            [skill["name"] for skill in response.json()],
            ["Pytest", "Python"],
        )

    def test_autocomplete_matches_prefix_only(self):
        response = self.client.get(
            self.autocomplete_url,
            {"q": "thon"},
        )

        self.assertEqual(response.json(), [])

    def test_autocomplete_case_insensitive(self):
        response = self.client.get(
            self.autocomplete_url,
            {"q": "DJANGO"},
        )

        self.assertEqual(
            response.json(),
            [
                {
                    "id": self.django.pk,
                    "name": "Django",
                }
            ],
        )

    def test_autocomplete_limit(self):
        Skill.objects.bulk_create(
            [
                Skill(name=f"TestSkill{i:02}")
                for i in range(15)
            ]
        )

        response = self.client.get(
            self.autocomplete_url,
            {"q": "TestSkill"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 10)

        self.assertEqual(
            [skill["name"] for skill in response.json()],
            [
                f"TestSkill{i:02}"
                for i in range(10)
            ],
        )

    def test_autocomplete_alphabetical_order(self):
        response = self.client.get(
            self.autocomplete_url,
        )

        self.assertEqual(
            [skill["name"] for skill in response.json()],
            ["Django", "Pytest", "Python"],
        )

    def test_add_existing_skill(self):
        self.client.force_login(self.user)

        response = self.post_json(
            self.add_url,
            {"skill_id": self.python.pk},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json(),
            {
                "id": self.python.pk,
                "skill_id": self.python.pk,
                "name": "Python",
                "created": False,
                "added": True,
            },
        )

        self.assertTrue(
            self.user.skills.filter(
                pk=self.python.pk
            ).exists()
        )

    def test_add_existing_skill_string_id(self):
        self.client.force_login(self.user)

        response = self.post_json(
            self.add_url,
            {"skill_id": str(self.python.pk)},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["added"])

    def test_create_new_skill(self):
        self.client.force_login(self.user)

        response = self.post_json(
            self.add_url,
            {"name": "FastAPI"},
        )

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertTrue(result["created"])
        self.assertTrue(result["added"])

        skill = Skill.objects.get(name="FastAPI")

        self.assertEqual(result["skill_id"], skill.pk)

        self.assertTrue(
            self.user.skills.filter(pk=skill.pk).exists()
        )

    def test_skill_name_is_trimmed(self):
        self.client.force_login(self.user)

        response = self.post_json(
            self.add_url,
            {"name": "  FastAPI  "},
        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            Skill.objects.filter(name="FastAPI").exists()
        )

    def test_existing_skill_by_name(self):
        self.client.force_login(self.user)

        response = self.post_json(
            self.add_url,
            {"name": "python"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["created"])
        self.assertTrue(response.json()["added"])

        self.assertEqual(
            response.json()["skill_id"],
            self.python.pk,
        )

        self.assertEqual(
            Skill.objects.filter(
                name__iexact="python"
            ).count(),
            1,
        )

    def test_add_duplicate_skill(self):
        self.client.force_login(self.user)
        self.user.skills.add(self.python)

        response = self.post_json(
            self.add_url,
            {"skill_id": self.python.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["added"])
        self.assertFalse(response.json()["created"])
        self.assertEqual(self.user.skills.count(), 1)

    def test_add_nonexistent_skill(self):
        self.client.force_login(self.user)

        response = self.post_json(
            self.add_url,
            {"skill_id": 999999},
        )

        self.assertEqual(response.status_code, 404)

    def test_add_invalid_skill_id(self):
        self.client.force_login(self.user)

        for value in ("abc", -1, 0, True, 1.5, None):
            with self.subTest(value=value):
                response = self.post_json(
                    self.add_url,
                    {"skill_id": value},
                )

                self.assertEqual(
                    response.status_code,
                    400,
                )

    def test_add_empty_skill_name(self):
        self.client.force_login(self.user)

        response = self.post_json(
            self.add_url,
            {"name": "   "},
        )

        self.assertEqual(response.status_code, 400)

    def test_add_skill_at_limit(self):
        self.client.force_login(self.user)
        response = self.post_json(self.add_url, {"name": "я" * 124})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.user.skills.filter(name="я" * 124).exists())

    def test_add_skill_name_max_length(self):
        self.client.force_login(self.user)

        response = self.post_json(
            self.add_url,
            {"name": "a" * 125},
        )

        self.assertEqual(response.status_code, 400)

    def test_add_skill_invalid_name_type(self):
        self.client.force_login(self.user)

        response = self.post_json(
            self.add_url,
            {"name": 123},
        )

        self.assertEqual(response.status_code, 400)

    def test_add_skill_without_parameters(self):
        self.client.force_login(self.user)

        response = self.post_json(
            self.add_url,
            {},
        )

        self.assertEqual(response.status_code, 400)

    def test_add_skill_with_both_parameters(self):
        self.client.force_login(self.user)

        response = self.post_json(
            self.add_url,
            {
                "skill_id": self.python.pk,
                "name": "FastAPI",
            },
        )

        self.assertEqual(response.status_code, 400)

    def test_add_skill_invalid_json(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.add_url,
            data="invalid-json",
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)

    def test_add_skill_json_array(self):
        self.client.force_login(self.user)

        response = self.post_json(
            self.add_url,
            ["Python"],
        )

        self.assertEqual(response.status_code, 400)

    def test_add_skill_requires_authentication(self):
        response = self.post_json(
            self.add_url,
            {"skill_id": self.python.pk},
        )

        self.assertEqual(response.status_code, 401)
        self.assertFalse(self.user.skills.exists())

    def test_cannot_add_skill_to_other_user(self):
        self.client.force_login(self.other_user)

        response = self.post_json(
            self.add_url,
            {"skill_id": self.python.pk},
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.user.skills.exists())

    def test_add_skill_get_not_allowed(self):
        self.client.force_login(self.user)

        response = self.client.get(self.add_url)

        self.assertEqual(response.status_code, 405)

    def test_remove_skill(self):
        self.client.force_login(self.user)
        self.user.skills.add(self.python)

        response = self.client.post(self.remove_url)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["removed"])
        self.assertFalse(self.user.skills.exists())

        self.assertTrue(
            Skill.objects.filter(
                pk=self.python.pk
            ).exists()
        )

    def test_remove_skill_preserves_other_user_skill(self):
        self.client.force_login(self.user)

        self.user.skills.add(self.python)
        self.other_user.skills.add(self.python)

        response = self.client.post(self.remove_url)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.user.skills.exists())

        self.assertTrue(
            self.other_user.skills.filter(
                pk=self.python.pk
            ).exists()
        )

    def test_remove_skill_not_in_profile(self):
        self.client.force_login(self.user)

        response = self.client.post(self.remove_url)

        self.assertEqual(response.status_code, 404)

    def test_remove_nonexistent_skill(self):
        self.client.force_login(self.user)

        url = reverse(
            "users:skill-remove",
            kwargs={
                "pk": self.user.pk,
                "skill_id": 999999,
            },
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, 404)

    def test_remove_skill_requires_authentication(self):
        self.user.skills.add(self.python)

        response = self.client.post(self.remove_url)

        self.assertEqual(response.status_code, 401)
        self.assertTrue(self.user.skills.exists())

    def test_cannot_remove_other_user_skill(self):
        self.client.force_login(self.other_user)
        self.user.skills.add(self.python)

        response = self.client.post(self.remove_url)

        self.assertEqual(response.status_code, 403)
        self.assertTrue(self.user.skills.exists())

    def test_remove_skill_get_not_allowed(self):
        self.client.force_login(self.user)

        response = self.client.get(self.remove_url)

        self.assertEqual(response.status_code, 405)

    def test_skill_mutation_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)

        response = client.post(
            self.add_url,
            data=json.dumps(
                {"skill_id": self.python.pk}
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.user.skills.exists())

    def test_owner_can_manage_skills_in_profile(self):
        self.client.force_login(self.user)
        self.user.skills.add(self.python)

        response = self.client.get(
            reverse(
                "users:profile",
                kwargs={"pk": self.user.pk},
            )
        )

        self.assertContains(response, 'id="add-skill-btn"')
        self.assertContains(response, "remove-skill-btn")

    def test_guest_cannot_manage_profile_skills(self):
        self.user.skills.add(self.python)

        response = self.client.get(
            reverse(
                "users:profile",
                kwargs={"pk": self.user.pk},
            )
        )

        self.assertContains(response, "Python")
        self.assertNotContains(
            response,
            'id="add-skill-btn"',
        )
        self.assertNotContains(
            response,
            "remove-skill-btn",
        )

    def test_other_user_cannot_manage_profile_skills(self):
        self.client.force_login(self.other_user)
        self.user.skills.add(self.python)

        response = self.client.get(
            reverse(
                "users:profile",
                kwargs={"pk": self.user.pk},
            )
        )

        self.assertContains(response, "Python")
        self.assertNotContains(
            response,
            'id="add-skill-btn"',
        )
        self.assertNotContains(
            response,
            "remove-skill-btn",
        )
