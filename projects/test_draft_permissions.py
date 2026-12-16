from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase
from django.urls import reverse

from projects.models import Project, ProjectMembership


User = get_user_model()


class ProjectDraftPermissionsTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            email="owner@example.com",
            password="SecurePass!2026",
        )

        cls.other_user = User.objects.create_user(
            email="other@example.com",
            password="SecurePass!2026",
        )

        cls.owner_draft = Project.objects.create(
            owner=cls.owner,
            title="Owner draft",
            description="Private owner project",
            status=Project.Status.DRAFT,
        )

        cls.other_draft = Project.objects.create(
            owner=cls.other_user,
            title="Other draft",
            description="Private other project",
            status=Project.Status.DRAFT,
        )

        cls.open_project = Project.objects.create(
            owner=cls.owner,
            title="Open project",
            description="Public open project",
            status=Project.Status.OPEN,
        )

        cls.closed_project = Project.objects.create(
            owner=cls.owner,
            title="Closed project",
            description="Public closed project",
            status=Project.Status.CLOSED,
        )

    def setUp(self):
        self.list_url = reverse(
            "project-list-create"
        )

        self.owner_detail_url = reverse(
            "project-detail",
            kwargs={"pk": self.owner_draft.pk},
        )

        self.other_detail_url = reverse(
            "project-detail",
            kwargs={"pk": self.other_draft.pk},
        )

        self.open_detail_url = reverse(
            "project-detail",
            kwargs={"pk": self.open_project.pk},
        )

    def test_owner_sees_own_draft_in_list(self):
        self.client.force_authenticate(
            user=self.owner
        )

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        project_ids = [
            project["id"]
            for project in response.data["results"]
        ]

        self.assertIn(
            self.owner_draft.pk,
            project_ids,
        )

    def test_user_does_not_see_other_draft_in_list(self):
        self.client.force_authenticate(
            user=self.owner
        )

        response = self.client.get(self.list_url)

        project_ids = [
            project["id"]
            for project in response.data["results"]
        ]

        self.assertNotIn(
            self.other_draft.pk,
            project_ids,
        )

    def test_user_sees_open_projects(self):
        self.client.force_authenticate(
            user=self.other_user
        )

        response = self.client.get(self.list_url)

        project_ids = [
            project["id"]
            for project in response.data["results"]
        ]

        self.assertIn(
            self.open_project.pk,
            project_ids,
        )

    def test_user_sees_closed_projects(self):
        self.client.force_authenticate(
            user=self.other_user
        )

        response = self.client.get(self.list_url)

        project_ids = [
            project["id"]
            for project in response.data["results"]
        ]

        self.assertIn(
            self.closed_project.pk,
            project_ids,
        )

    def test_owner_can_view_own_draft(self):
        self.client.force_authenticate(
            user=self.owner
        )

        response = self.client.get(
            self.owner_detail_url
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["id"],
            self.owner_draft.pk,
        )

    def test_other_user_cannot_view_draft(self):
        self.client.force_authenticate(
            user=self.owner
        )

        response = self.client.get(
            self.other_detail_url
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_user_can_view_published_project(self):
        self.client.force_authenticate(
            user=self.other_user
        )

        response = self.client.get(
            self.open_detail_url
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_other_user_cannot_edit_draft(self):
        self.client.force_authenticate(
            user=self.owner
        )

        response = self.client.patch(
            self.other_detail_url,
            {
                "title": "Hacked title",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.other_draft.refresh_from_db()

        self.assertEqual(
            self.other_draft.title,
            "Other draft",
        )

    def test_other_user_cannot_open_draft(self):
        self.client.force_authenticate(
            user=self.owner
        )

        url = reverse(
            "project-open",
            kwargs={"pk": self.other_draft.pk},
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_other_user_cannot_close_draft(self):
        self.client.force_authenticate(
            user=self.owner
        )

        url = reverse(
            "project-close",
            kwargs={"pk": self.other_draft.pk},
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_other_user_cannot_apply_to_draft(self):
        self.client.force_authenticate(
            user=self.owner
        )

        url = reverse(
            "project-apply",
            kwargs={"pk": self.other_draft.pk},
        )

        response = self.client.post(
            url,
            {
                "role": ProjectMembership.Role.BACKEND,
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.assertFalse(
            self.other_draft.memberships.exists()
        )

    def test_other_user_cannot_view_draft_members(self):
        self.client.force_authenticate(
            user=self.owner
        )

        url = reverse(
            "project-members",
            kwargs={"pk": self.other_draft.pk},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_unauthenticated_user_cannot_list_projects(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_unauthenticated_user_cannot_view_project(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(
            self.open_detail_url
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )
