from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from projects.models import Project, ProjectMembership

User = get_user_model()


class ProjectMembershipAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            email="owner@example.com",
            password="SecurePass!2026",
            first_name="Owner",
            last_name="User",
        )

        cls.user = User.objects.create_user(
            email="member@example.com",
            password="SecurePass!2026",
            first_name="Member",
            last_name="User",
        )

        cls.project = Project.objects.create(
            owner=cls.owner,
            name="Open project",
            description="Project description",
            status=Project.Status.OPEN,
        )

        cls.closed_project = Project.objects.create(
            owner=cls.owner,
            name="Closed project",
            description="Project description",
            status=Project.Status.CLOSED,
        )

        cls.draft_project = Project.objects.create(
            owner=cls.owner,
            name="Draft project",
            description="Project description",
            is_draft=True,
            status=Project.Status.CLOSED,
        )

    def setUp(self):
        self.client.force_authenticate(
            user=self.user,
        )

        self.join_url = self.project_url(
            "project-join",
            self.project,
        )

        self.leave_url = self.project_url(
            "project-leave",
            self.project,
        )

        self.role_data = {
            "role": ProjectMembership.Role.BACKEND,
        }

    def project_url(self, name, project):
        return reverse(
            name,
            kwargs={"project_id": project.pk},
        )

    def create_membership(
        self,
        membership_status=ProjectMembership.Status.ACCEPTED,
        project=None,
    ):
        return ProjectMembership.objects.create(
            project=project or self.project,
            user=self.user,
            role=ProjectMembership.Role.BACKEND,
            status=membership_status,
        )

    def test_join_project(self):
        response = self.client.post(
            self.join_url,
            self.role_data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        membership = ProjectMembership.objects.get(
            project=self.project,
            user=self.user,
        )

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.ACCEPTED,
        )

        self.assertIsNotNone(
            membership.joined_at,
        )

        self.assertEqual(
            response.data["id"],
            membership.pk,
        )

    def test_join_project_twice(self):
        first_response = self.client.post(
            self.join_url,
            self.role_data,
        )

        second_response = self.client.post(
            self.join_url,
            self.role_data,
        )

        self.assertEqual(
            first_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            first_response.data["id"],
            second_response.data["id"],
        )

        self.assertEqual(
            ProjectMembership.objects.filter(
                project=self.project,
                user=self.user,
            ).count(),
            1,
        )

    def test_join_does_not_change_existing_role(self):
        membership = self.create_membership()

        response = self.client.post(
            self.join_url,
            {
                "role": ProjectMembership.Role.FRONTEND,
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        membership.refresh_from_db()

        self.assertEqual(
            membership.role,
            ProjectMembership.Role.BACKEND,
        )

    def test_join_requires_authentication(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(
            self.join_url,
            self.role_data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_owner_cannot_join_own_project(self):
        self.client.force_authenticate(
            user=self.owner,
        )

        response = self.client.post(
            self.join_url,
            self.role_data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_cannot_join_closed_project(self):
        url = self.project_url(
            "project-join",
            self.closed_project,
        )

        response = self.client.post(
            url,
            self.role_data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_cannot_join_other_users_draft(self):
        url = self.project_url(
            "project-join",
            self.draft_project,
        )

        response = self.client.post(
            url,
            self.role_data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_join_with_invalid_role(self):
        response = self.client.post(
            self.join_url,
            {
                "role": "INVALID_ROLE",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertFalse(
            ProjectMembership.objects.filter(
                project=self.project,
                user=self.user,
            ).exists()
        )

    def test_join_without_role(self):
        response = self.client.post(
            self.join_url,
            {},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_pending_application_cannot_bypass_approval(self):
        membership = self.create_membership(
            ProjectMembership.Status.PENDING,
        )

        response = self.client.post(
            self.join_url,
            self.role_data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        membership.refresh_from_db()

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.PENDING,
        )

    def test_rejected_application_cannot_bypass_approval(self):
        membership = self.create_membership(
            ProjectMembership.Status.REJECTED,
        )

        response = self.client.post(
            self.join_url,
            self.role_data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        membership.refresh_from_db()

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.REJECTED,
        )

    def test_rejected_application_can_be_resubmitted(self):
        membership = self.create_membership(
            ProjectMembership.Status.REJECTED,
        )

        url = self.project_url(
            "project-apply",
            self.project,
        )

        response = self.client.post(
            url,
            self.role_data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        membership.refresh_from_db()

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.PENDING,
        )

    def test_apply_still_creates_pending_application(self):
        url = self.project_url(
            "project-apply",
            self.project,
        )

        response = self.client.post(
            url,
            self.role_data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            response.data["status"],
            ProjectMembership.Status.PENDING,
        )

    def test_leave_project(self):
        membership = self.create_membership()

        response = self.client.post(
            self.leave_url,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            ProjectMembership.objects.filter(
                pk=membership.pk,
            ).exists()
        )

    def test_leave_project_twice(self):
        self.create_membership()

        first_response = self.client.post(
            self.leave_url,
        )

        second_response = self.client.post(
            self.leave_url,
        )

        self.assertEqual(
            first_response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

    def test_leave_closed_project(self):
        membership = self.create_membership(
            project=self.closed_project,
        )

        url = self.project_url(
            "project-leave",
            self.closed_project,
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            ProjectMembership.objects.filter(
                pk=membership.pk,
            ).exists()
        )

    def test_owner_cannot_leave_own_project(self):
        self.client.force_authenticate(
            user=self.owner,
        )

        response = self.client.post(
            self.leave_url,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_leave_requires_authentication(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(
            self.leave_url,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_leave_does_not_delete_pending_application(self):
        membership = self.create_membership(
            ProjectMembership.Status.PENDING,
        )

        response = self.client.post(
            self.leave_url,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        membership.refresh_from_db()

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.PENDING,
        )

    def test_cannot_leave_other_users_draft(self):
        url = self.project_url(
            "project-leave",
            self.draft_project,
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_can_rejoin_after_leaving(self):
        self.create_membership()

        self.client.post(self.leave_url)

        response = self.client.post(
            self.join_url,
            self.role_data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertTrue(
            ProjectMembership.objects.filter(
                project=self.project,
                user=self.user,
                status=ProjectMembership.Status.ACCEPTED,
            ).exists()
        )

    def test_cannot_accept_application_in_other_users_draft(self):
        membership = self.create_membership(
            ProjectMembership.Status.PENDING,
            project=self.draft_project,
        )

        url = reverse(
            "membership-accept",
            kwargs={"membership_id": membership.pk},
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_cannot_reject_application_in_other_users_draft(self):
        membership = self.create_membership(
            ProjectMembership.Status.PENDING,
            project=self.draft_project,
        )

        url = reverse(
            "membership-reject",
            kwargs={"membership_id": membership.pk},
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_html_join_cannot_bypass_rejected_application(self):
        membership = self.create_membership(
            ProjectMembership.Status.REJECTED,
        )

        self.client.force_login(self.user)

        url = self.project_url(
            "projects:join",
            self.project,
        )

        response = self.client.post(
            url,
            self.role_data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        membership.refresh_from_db()

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.REJECTED,
        )

    def test_html_join_cannot_bypass_pending_application(self):
        membership = self.create_membership(
            ProjectMembership.Status.PENDING,
        )

        self.client.force_login(self.user)

        url = self.project_url(
            "projects:join",
            self.project,
        )

        response = self.client.post(
            url,
            self.role_data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        membership.refresh_from_db()

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.PENDING,
        )
