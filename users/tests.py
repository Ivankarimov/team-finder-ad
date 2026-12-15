
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework import status

from .models import Skill

User = get_user_model()


class UserProfileAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="user1@example.com",
            password="test123",
            first_name="Ivan",
            last_name="Ivanov",
        )

        self.other_user = User.objects.create_user(
            email="user2@example.com",
            password="test123",
            first_name="Petr",
            last_name="Petrov",
        )

        self.skill = Skill.objects.create(name="Программирование")

        self.user.skills.add(self.skill)

        self.client.force_authenticate(user=self.user)

    def test_get_own_profile(self):
        response = self.client.get("/api/users/me/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], self.user.email)
        self.assertEqual(response.data["skills"], ["Программирование"])

    def test_update_own_profile(self):
        response = self.client.patch(
            "/api/users/me/",
            {"first_name": "Alex"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Alex")

    def test_get_public_profile(self):
        response = self.client.get(
            f"/api/users/{self.other_user.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn("email", response.data)
        self.assertNotIn("phone", response.data)

    def test_get_skills(self):
        response = self.client.get("/api/users/skills/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], "Программирование")

    def test_update_own_skills(self):
        response = self.client.patch(
            "/api/users/me/skills/",
            {"skills": [self.skill.id]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            list(self.user.skills.values_list("id", flat=True)),
            [self.skill.id],
        )

    def test_cannot_update_other_profile(self):
        response = self.client.patch(
            f"/api/users/{self.other_user.id}/",
            {"first_name": "Hacked"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        self.other_user.refresh_from_db()
        self.assertEqual(self.other_user.first_name, "Petr")

    def test_skills_update_with_invalid_id(self):
        response = self.client.patch(
            "/api/users/me/skills/",
            {"skills": [9999]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class UserSearchAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="user1@example.com",
            password="test123",
            first_name="Ivan",
            last_name="Ivanov",
        )

        self.backend = User.objects.create_user(
            email="user2@example.com",
            password="test123",
            first_name="Petr",
            last_name="Petrov",
        )

        self.frontend = User.objects.create_user(
            email="user3@example.com",
            password="test123",
            first_name="Alex",
            last_name="Smirnov",
        )

        self.inactive = User.objects.create_user(
            email="user4@example.com",
            password="test123",
            first_name="Inactive",
            last_name="User",
            is_active=False,
        )

        self.python = Skill.objects.create(name="Python")
        self.django = Skill.objects.create(name="Django")
        self.javascript = Skill.objects.create(name="JavaScript")

        self.user.skills.add(self.python)
        self.backend.skills.add(self.python, self.django)
        self.frontend.skills.add(self.javascript)

        self.client.force_authenticate(user=self.user)

    def test_get_users(self):
        response = self.client.get("/api/users/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        returned_ids = {
            item["id"] for item in response.data["results"]
        }

        self.assertEqual(
            returned_ids,
            {self.user.id, self.backend.id, self.frontend.id},
        )
        self.assertNotIn(self.inactive.id, returned_ids)

    def test_search_by_first_name(self):
        response = self.client.get(
            "/api/users/",
            {"search": "petr"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data["results"]],
            [self.backend.id],
        )

    def test_search_by_last_name(self):
        response = self.client.get(
            "/api/users/",
            {"search": "smirnov"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data["results"]],
            [self.frontend.id],
        )

    def test_filter_by_single_skill(self):
        response = self.client.get(
            "/api/users/",
            {"skills": str(self.django.id)},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data["results"]],
            [self.backend.id],
        )

    def test_filter_by_multiple_skills(self):
        response = self.client.get(
            "/api/users/",
            {"skills": f"{self.django.id},{self.javascript.id}"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        returned_ids = {
            item["id"] for item in response.data["results"]
        }

        self.assertEqual(
            returned_ids,
            {self.backend.id, self.frontend.id},
        )

    def test_combine_search_and_skills(self):
        response = self.client.get(
            "/api/users/",
            {
                "search": "ivan",
                "skills": str(self.python.id),
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data["results"]],
            [self.user.id],
        )

    def test_invalid_skills_format(self):
        response = self.client.get(
            "/api/users/",
            {"skills": "1,abc"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_nonexistent_skill_id(self):
        response = self.client.get(
            "/api/users/",
            {"skills": "9999"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_empty_search_returns_all_active_users(self):
        response = self.client.get(
            "/api/users/",
            {"search": "   "},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 3)

