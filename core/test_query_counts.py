from contextlib import contextmanager

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from projects.models import Project, ProjectMembership
from users.models import Skill, User


class QueryCountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email="owner@example.org", first_name="Автор")
        cls.skill = Skill.objects.create(name="Python")
        cls.owner.skills.add(cls.skill)
        cls.project = cls.add_project(0)

    @classmethod
    def add_project(cls, index):
        project = Project.objects.create(
            owner=cls.owner, title=f"Проект {index}", status=Project.Status.OPEN
        )
        project.required_skills.add(cls.skill)
        return project

    def add_members(self, index):
        for status in (ProjectMembership.Status.ACCEPTED, ProjectMembership.Status.PENDING):
            user = User.objects.create_user(
                email=f"{index}-{status}@example.org", first_name=f"{status}-{index}"
            )
            user.skills.add(self.skill)
            ProjectMembership.objects.create(
                project=self.project, user=user, role=ProjectMembership.Role.OTHER, status=status
            )

    def setUp(self):
        self.api = APIClient()
        self.api.force_authenticate(self.owner)

    @contextmanager
    def list_queries(self, count):
        with self.assertNumQueries(count) as queries:
            yield
        for query in queries:
            self.assertNotIn('"password"', query["sql"])

    def test_project_lists_and_profile(self):
        for index in (0, 7):
            for number in range(1, index + 1):
                self.add_project(number)
            with self.subTest(projects=index + 1):
                with self.list_queries(2):
                    listing = self.client.get(reverse("projects:list"))
                self.assertContains(listing, "Автор", count=index + 1)
                with self.assertNumQueries(3):
                    profile = self.client.get(reverse("users:profile", args=[self.owner.pk]))
                self.assertContains(profile, f"Проект {index}")
                with self.list_queries(3):
                    response = self.api.get(reverse("project-list-create"))
                self.assertEqual(len(response.data["results"]), index + 1)
                for project in response.data["results"]:
                    self.assertEqual(project["required_skills"], [self.skill.pk])
                    self.assertEqual(project["owner"], self.owner.pk)

    def test_participants_and_user_search(self):
        self.add_members(0)
        for index in (0, 4):
            for number in range(1, index + 1):
                self.add_members(number)
            with self.subTest(users=2 * index + 3):
                with self.list_queries(3):
                    page = self.client.get(reverse("users:participants"), {"skill": "Python"})
                self.assertContains(page, f"ACCEPTED-{index}")
                with self.list_queries(3):
                    response = self.api.get(reverse("user-list"), {"page_size": 12})
                self.assertEqual(len(response.data["results"]), 2 * index + 3)
                for user in response.data["results"]:
                    self.assertEqual(user["skills"], ["Python"])

    def test_members_and_pending_applications(self):
        self.client.force_login(self.owner)
        self.add_members(0)
        for index in (0, 7):
            for number in range(1, index + 1):
                self.add_members(number)
            with self.subTest(members=index + 1):
                with self.assertNumQueries(5):
                    page = self.client.get(reverse("projects:detail", args=[self.project.pk]))
                self.assertContains(page, f"ACCEPTED-{index}")
                self.assertContains(page, f"PENDING-{index}")
                with self.list_queries(2):
                    response = self.api.get(reverse("project-members", args=[self.project.pk]))
                self.assertEqual(len(response.data), index + 1)
