
from rest_framework.test import APITestCase
from users.models import Skill
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Project, ProjectMembership
from .services import (
    accept_application,
    apply_to_project,
    close_project,
    create_project,
    get_project_members,
    open_project,
    reject_application,
    update_project,
)


User = get_user_model()


class ProjectServicesTest(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="testpassword",
        )
        self.user = User.objects.create_user(
            email="user@example.com",
            password="testpassword",
        )

        self.project = create_project(
            owner=self.owner,
            title="Test project",
            description="Test description",
        )

    def test_create_project(self):
        self.assertEqual(self.project.owner, self.owner)
        self.assertEqual(self.project.status, Project.Status.DRAFT)

    def test_owner_is_not_automatically_member(self):
        self.assertFalse(
            ProjectMembership.objects.filter(
                project=self.project,
                user=self.owner,
            ).exists()
        )

    def test_update_project(self):
        update_project(
            project=self.project,
            actor=self.owner,
            title="Updated title",
        )

        self.project.refresh_from_db()
        self.assertEqual(self.project.title, "Updated title")

    def test_only_owner_can_update_project(self):
        with self.assertRaises(PermissionDenied):
            update_project(
                project=self.project,
                actor=self.user,
                title="Unauthorized update",
            )

    def test_open_and_close_project(self):
        open_project(project=self.project, actor=self.owner)

        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.OPEN)

        close_project(project=self.project, actor=self.owner)

        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.CLOSED)


class MembershipServicesTest(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="testpassword",
        )
        self.user = User.objects.create_user(
            email="user@example.com",
            password="testpassword",
        )

        self.project = create_project(
            owner=self.owner,
            title="Test project",
            description="Test description",
        )

        open_project(project=self.project, actor=self.owner)

    def test_apply_to_project(self):
        membership = apply_to_project(
            project=self.project,
            user=self.user,
            role=ProjectMembership.Role.BACKEND,
        )

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.PENDING,
        )

    def test_duplicate_application_is_rejected(self):
        apply_to_project(
            project=self.project,
            user=self.user,
            role=ProjectMembership.Role.BACKEND,
        )

        with self.assertRaises(ValidationError):
            apply_to_project(
                project=self.project,
                user=self.user,
                role=ProjectMembership.Role.FRONTEND,
            )

    def test_database_prevents_duplicate_membership(self):
        apply_to_project(
            project=self.project,
            user=self.user,
            role=ProjectMembership.Role.BACKEND,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ProjectMembership.objects.create(
                    project=self.project,
                    user=self.user,
                    role=ProjectMembership.Role.FRONTEND,
                )

    def test_cannot_apply_to_closed_project(self):
        close_project(project=self.project, actor=self.owner)

        with self.assertRaises(ValidationError):
            apply_to_project(
                project=self.project,
                user=self.user,
                role=ProjectMembership.Role.BACKEND,
            )

    def test_cannot_apply_to_own_project(self):
        with self.assertRaises(ValidationError):
            apply_to_project(
                project=self.project,
                user=self.owner,
                role=ProjectMembership.Role.BACKEND,
            )

    def test_accept_application(self):
        membership = apply_to_project(
            project=self.project,
            user=self.user,
            role=ProjectMembership.Role.BACKEND,
        )

        accept_application(
            membership=membership,
            actor=self.owner,
        )

        membership.refresh_from_db()

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.ACCEPTED,
        )
        self.assertIsNotNone(membership.joined_at)

    def test_reject_application(self):
        membership = apply_to_project(
            project=self.project,
            user=self.user,
            role=ProjectMembership.Role.BACKEND,
        )

        reject_application(
            membership=membership,
            actor=self.owner,
        )

        membership.refresh_from_db()

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.REJECTED,
        )
        self.assertIsNone(membership.joined_at)

    def test_resubmit_rejected_application(self):
        membership = apply_to_project(
            project=self.project,
            user=self.user,
            role=ProjectMembership.Role.BACKEND,
        )

        reject_application(
            membership=membership,
            actor=self.owner,
        )

        membership = apply_to_project(
            project=self.project,
            user=self.user,
            role=ProjectMembership.Role.FRONTEND,
        )

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.PENDING,
        )
        self.assertEqual(
            membership.role,
            ProjectMembership.Role.FRONTEND,
        )

    def test_get_project_members(self):
        membership = apply_to_project(
            project=self.project,
            user=self.user,
            role=ProjectMembership.Role.BACKEND,
        )

        accept_application(
            membership=membership,
            actor=self.owner,
        )

        members = get_project_members(self.project)

        self.assertEqual(members.count(), 1)
        self.assertEqual(members.first().user, self.user)


class ProjectSearchAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="user@example.com",
            password="testpassword",
        )
        self.client.force_authenticate(user=self.user)

        self.python = Skill.objects.create(name="Python")
        self.django = Skill.objects.create(name="Django")
        self.sql = Skill.objects.create(name="SQL")

        self.backend_open = Project.objects.create(
            title="Backend API",
            description="Backend project",
            owner=self.user,
            status=Project.Status.OPEN,
        )
        self.backend_open.required_skills.add(
            self.python,
            self.django,
        )

        self.backend_closed = Project.objects.create(
            title="Backend service",
            description="Closed backend project",
            owner=self.user,
            status=Project.Status.CLOSED,
        )
        self.backend_closed.required_skills.add(self.python)

        self.frontend_open = Project.objects.create(
            title="Frontend application",
            description="Frontend project",
            owner=self.user,
            status=Project.Status.OPEN,
        )
        self.frontend_open.required_skills.add(self.django)

        self.data_open = Project.objects.create(
            title="Data platform",
            description="Data project",
            owner=self.user,
            status=Project.Status.OPEN,
        )
        self.data_open.required_skills.add(self.sql)

    def get_project_ids(self, response):
        data = response.data

        if isinstance(data, dict):
            data = data["results"]

        return [project["id"] for project in data]

    def test_search_by_title(self):
        response = self.client.get(
            "/api/projects/",
            {"search": "Backend"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(
            self.get_project_ids(response),
            [
                self.backend_open.id,
                self.backend_closed.id,
            ],
        )

    def test_search_is_case_insensitive(self):
        response = self.client.get(
            "/api/projects/",
            {"search": "bAcKeNd"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(
            self.get_project_ids(response),
            [
                self.backend_open.id,
                self.backend_closed.id,
            ],
        )

    def test_filter_by_status(self):
        response = self.client.get(
            "/api/projects/",
            {"status": Project.Status.OPEN},
        )

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(
            self.get_project_ids(response),
            [
                self.backend_open.id,
                self.frontend_open.id,
                self.data_open.id,
            ],
        )

    def test_filter_by_single_skill(self):
        response = self.client.get(
            "/api/projects/",
            {"skills": str(self.python.id)},
        )

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(
            self.get_project_ids(response),
            [
                self.backend_open.id,
                self.backend_closed.id,
            ],
        )

    def test_filter_by_multiple_skills_uses_or_logic(self):
        response = self.client.get(
            "/api/projects/",
            {"skills": (f"{self.python.id},{self.django.id}")},
        )

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(
            self.get_project_ids(response),
            [
                self.backend_open.id,
                self.backend_closed.id,
                self.frontend_open.id,
            ],
        )

    def test_combine_multiple_filters(self):
        response = self.client.get(
            "/api/projects/",
            {
                "search": "Backend",
                "status": Project.Status.OPEN,
                "skills": (f"{self.python.id},{self.django.id}"),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.get_project_ids(response),
            [self.backend_open.id],
        )

    def test_multiple_skills_do_not_return_duplicates(self):
        response = self.client.get(
            "/api/projects/",
            {"skills": (f"{self.python.id},{self.django.id}")},
        )

        self.assertEqual(response.status_code, 200)

        project_ids = self.get_project_ids(response)

        self.assertEqual(len(project_ids), len(set(project_ids)))

    def test_invalid_status_returns_400(self):
        response = self.client.get(
            "/api/projects/",
            {"status": "INVALID"},
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_skill_ids_format_returns_400(self):
        response = self.client.get(
            "/api/projects/",
            {"skills": f"{self.python.id},invalid"},
        )

        self.assertEqual(response.status_code, 400)

    def test_search_without_results_returns_empty_list(self):
        response = self.client.get(
            "/api/projects/",
            {"search": "nonexistent-project"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.get_project_ids(response), [])

    def test_default_page_size_is_ten(self):
        for i in range(10):
            Project.objects.create(
                title=f"Extra project {i}",
                description="Pagination test",
                owner=self.user,
            )

        response = self.client.get("/api/projects/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 10)
        self.assertEqual(response.data["count"], 14)

    def test_can_go_to_second_page(self):
        for i in range(10):
            Project.objects.create(
                title=f"Extra project {i}",
                description="Pagination test",
                owner=self.user,
            )

        first_page = self.client.get("/api/projects/")
        second_page = self.client.get(
            "/api/projects/",
            {"page": 2},
        )

        self.assertEqual(first_page.status_code, 200)
        self.assertEqual(second_page.status_code, 200)
        self.assertEqual(len(second_page.data["results"]), 4)

        first_ids = {
            project["id"]
            for project in first_page.data["results"]
        }
        second_ids = {
            project["id"]
            for project in second_page.data["results"]
        }

        self.assertFalse(first_ids & second_ids)

    def test_custom_page_size(self):
        response = self.client.get(
            "/api/projects/",
            {"page_size": 2},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 2)
        self.assertEqual(response.data["count"], 4)

    def test_page_size_is_limited_to_one_hundred(self):
        Project.objects.bulk_create([
            Project(
                title=f"Pagination project {i}",
                description="Pagination test",
                owner=self.user,
            )
            for i in range(101)
        ])

        response = self.client.get(
            "/api/projects/",
            {"page_size": 200},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 100)
        self.assertEqual(response.data["count"], 105)

    def test_filters_are_preserved_across_pages(self):
        for i in range(10):
            Project.objects.create(
                title=f"Backend extra {i}",
                description="Pagination test",
                owner=self.user,
                status=Project.Status.OPEN,
            )

        response = self.client.get(
            "/api/projects/",
            {
                "search": "Backend",
                "status": Project.Status.OPEN,
                "page": 2,
                "page_size": 2,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 11)
        self.assertEqual(len(response.data["results"]), 2)

        for project in response.data["results"]:
            self.assertIn("Backend", project["title"])
            self.assertEqual(project["status"], Project.Status.OPEN)

