from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import Project, ProjectMembership


User = get_user_model()


class ProjectWebTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            email="owner@example.com",
            password="SecurePass!2026",
            first_name="Ivan",
            last_name="Ivanov",
        )

        cls.user = User.objects.create_user(
            email="member@example.com",
            password="SecurePass!2026",
            first_name="Petr",
            last_name="Petrov",
        )

        cls.project = Project.objects.create(
            owner=cls.owner,
            title="Team Finder",
            description="Platform for developers",
            status=Project.Status.OPEN,
        )

        cls.closed_project = Project.objects.create(
            owner=cls.owner,
            title="Closed project",
            description="Closed description",
            status=Project.Status.CLOSED,
        )

        cls.draft = Project.objects.create(
            owner=cls.owner,
            title="Private draft",
            description="Private description",
            status=Project.Status.DRAFT,
        )

    def setUp(self):
        self.list_url = reverse("projects:list")
        self.create_url = reverse("projects:create")
        self.detail_url = self.project_url(
            "detail",
            self.project,
        )
        self.edit_url = self.project_url(
            "edit",
            self.project,
        )
        self.join_url = self.project_url(
            "join",
            self.project,
        )
        self.leave_url = self.project_url(
            "leave",
            self.project,
        )

        self.project_data = {
            "title": "New project",
            "description": "New project description",
            "status": Project.Status.OPEN,
        }

    def project_url(self, action, project):
        return reverse(
            f"projects:{action}",
            kwargs={"pk": project.pk},
        )

    def create_membership(
        self,
        status=ProjectMembership.Status.ACCEPTED,
    ):
        return ProjectMembership.objects.create(
            project=self.project,
            user=self.user,
            role=ProjectMembership.Role.BACKEND,
            status=status,
        )

    def test_home_redirect(self):
        response = self.client.get("/")

        self.assertRedirects(
            response,
            self.list_url,
        )

    def test_project_list_for_guest(self):
        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "projects/project_list.html",
        )

    def test_project_list_contains_published_projects(self):
        response = self.client.get(self.list_url)

        self.assertContains(response, self.project.title)
        self.assertContains(
            response,
            self.closed_project.title,
        )
        self.assertNotContains(
            response,
            self.draft.title,
        )

    def test_project_list_ordering(self):
        response = self.client.get(self.list_url)

        projects = list(
            response.context["page_obj"].object_list
        )

        self.assertEqual(
            projects,
            [self.closed_project, self.project],
        )

    def test_project_list_pagination(self):
        Project.objects.bulk_create(
            [
                Project(
                    owner=self.owner,
                    title=f"Project {i}",
                    description="Description",
                    status=Project.Status.OPEN,
                )
                for i in range(15)
            ]
        )

        response = self.client.get(self.list_url)
        page_obj = response.context["page_obj"]

        self.assertEqual(
            len(page_obj.object_list),
            12,
        )
        self.assertEqual(
            page_obj.paginator.count,
            17,
        )
        self.assertEqual(
            page_obj.paginator.num_pages,
            2,
        )

    def test_project_list_second_page(self):
        Project.objects.bulk_create(
            [
                Project(
                    owner=self.owner,
                    title=f"Project {i}",
                    description="Description",
                    status=Project.Status.OPEN,
                )
                for i in range(15)
            ]
        )

        response = self.client.get(
            self.list_url,
            {"page": 2},
        )

        self.assertEqual(
            len(response.context["page_obj"].object_list),
            5,
        )

    def test_project_detail_for_guest(self):
        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            self.project.title,
        )
        self.assertContains(
            response,
            self.project.description,
        )

    def test_draft_hidden_from_guest(self):
        response = self.client.get(
            self.project_url("detail", self.draft)
        )

        self.assertEqual(response.status_code, 404)

    def test_draft_hidden_from_other_user(self):
        self.client.force_login(self.user)

        response = self.client.get(
            self.project_url("detail", self.draft)
        )

        self.assertEqual(response.status_code, 404)

    def test_owner_can_view_draft(self):
        self.client.force_login(self.owner)

        response = self.client.get(
            self.project_url("detail", self.draft)
        )

        self.assertEqual(response.status_code, 200)

    def test_nonexistent_project(self):
        response = self.client.get(
            reverse(
                "projects:detail",
                kwargs={"pk": 999999},
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_create_requires_authentication(self):
        response = self.client.get(self.create_url)

        self.assertRedirects(
            response,
            (
                f"{reverse('users:login')}"
                f"?next={self.create_url}"
            ),
        )

    def test_create_project_page(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.create_url)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["is_edit"])

    def test_publish_and_edit_without_description(self):
        self.client.force_login(self.owner)
        data = {"title": "Без описания", "status": Project.Status.OPEN}
        response = self.client.post(self.create_url, data)
        project = Project.objects.get(title=data["title"])
        self.assertRedirects(response, self.project_url("detail", project))
        response = self.client.post(self.project_url("edit", project), {**data, "title": "Идея"})
        self.assertRedirects(response, self.project_url("detail", project))
        project.refresh_from_db()
        self.assertEqual((project.title, project.description), ("Идея", ""))

    def test_create_open_project(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.create_url,
            self.project_data,
        )

        project = Project.objects.get(
            title="New project"
        )

        self.assertEqual(project.owner, self.owner)
        self.assertEqual(
            project.status,
            Project.Status.OPEN,
        )

        self.assertRedirects(
            response,
            self.project_url("detail", project),
        )

    def test_create_closed_project(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.create_url,
            {
                **self.project_data,
                "status": Project.Status.CLOSED,
            },
        )

        project = Project.objects.get(
            title="New project"
        )

        self.assertEqual(
            project.status,
            Project.Status.CLOSED,
        )

        self.assertRedirects(
            response,
            self.project_url("detail", project),
        )

    def test_create_invalid_project(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.create_url,
            {
                **self.project_data,
                "title": "",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "title",
            response.context["form"].errors,
        )

        self.assertFalse(
            Project.objects.filter(
                title="New project"
            ).exists()
        )

    def test_create_project_invalid_status(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.create_url,
            {
                **self.project_data,
                "status": "INVALID",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "status",
            response.context["form"].errors,
        )

    def test_owner_cannot_be_forged(self):
        self.client.force_login(self.owner)

        self.client.post(
            self.create_url,
            {
                **self.project_data,
                "owner": self.user.pk,
            },
        )

        project = Project.objects.get(
            title="New project"
        )

        self.assertEqual(project.owner, self.owner)

    def test_edit_page_initial_values(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.edit_url)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["is_edit"])

        self.assertEqual(
            response.context["form"].initial["title"],
            self.project.title,
        )

    def test_owner_can_edit_project(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.edit_url,
            self.project_data,
        )

        self.assertRedirects(
            response,
            self.detail_url,
        )

        self.project.refresh_from_db()

        self.assertEqual(
            self.project.title,
            self.project_data["title"],
        )

    def test_edit_project_status(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.edit_url,
            {
                **self.project_data,
                "status": Project.Status.CLOSED,
            },
        )

        self.assertRedirects(
            response,
            self.detail_url,
        )

        self.project.refresh_from_db()

        self.assertEqual(
            self.project.status,
            Project.Status.CLOSED,
        )

    def test_other_user_cannot_edit_project(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.edit_url,
            self.project_data,
        )

        self.assertEqual(response.status_code, 403)

        self.project.refresh_from_db()

        self.assertEqual(
            self.project.title,
            "Team Finder",
        )

    def test_owner_can_close_project(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.project_url("close", self.project)
        )

        self.assertRedirects(
            response,
            self.detail_url,
        )

        self.project.refresh_from_db()

        self.assertEqual(
            self.project.status,
            Project.Status.CLOSED,
        )

    def test_owner_can_reopen_project(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.project_url(
                "open",
                self.closed_project,
            )
        )

        self.assertRedirects(
            response,
            self.project_url(
                "detail",
                self.closed_project,
            ),
        )

        self.closed_project.refresh_from_db()

        self.assertEqual(
            self.closed_project.status,
            Project.Status.OPEN,
        )

    def test_other_user_cannot_close_project(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.project_url("close", self.project)
        )

        self.assertEqual(response.status_code, 403)

    def test_close_project_get_not_allowed(self):
        self.client.force_login(self.owner)

        response = self.client.get(
            self.project_url("close", self.project)
        )

        self.assertEqual(response.status_code, 405)

    def test_cannot_close_closed_project(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.project_url(
                "close",
                self.closed_project,
            )
        )

        self.assertEqual(response.status_code, 400)

    def test_join_requires_authentication(self):
        response = self.client.post(
            self.join_url,
            {
                "role": ProjectMembership.Role.BACKEND,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            self.project.memberships.exists()
        )

    def test_join_project(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.join_url,
            {
                "role": ProjectMembership.Role.BACKEND,
            },
        )

        self.assertRedirects(
            response,
            self.detail_url,
        )

        membership = ProjectMembership.objects.get(
            project=self.project,
            user=self.user,
        )

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.ACCEPTED,
        )
        self.assertIsNotNone(membership.joined_at)

    def test_join_project_twice(self):
        self.client.force_login(self.user)

        for _ in range(2):
            self.client.post(
                self.join_url,
                {
                    "role": ProjectMembership.Role.BACKEND,
                },
            )

        self.assertEqual(
            self.project.memberships.filter(
                user=self.user,
            ).count(),
            1,
        )

    def test_cannot_join_closed_project(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.project_url(
                "join",
                self.closed_project,
            ),
            {
                "role": ProjectMembership.Role.BACKEND,
            },
        )

        self.assertEqual(response.status_code, 400)

        self.assertFalse(
            self.closed_project.memberships.exists()
        )

    def test_owner_cannot_join_own_project(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.join_url,
            {
                "role": ProjectMembership.Role.BACKEND,
            },
        )

        self.assertEqual(response.status_code, 400)

    def test_join_invalid_role(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.join_url,
            {"role": "INVALID"},
        )

        self.assertEqual(response.status_code, 400)

        self.assertFalse(
            self.project.memberships.exists()
        )

    def test_leave_project(self):
        self.client.force_login(self.user)
        self.create_membership()

        response = self.client.post(self.leave_url)

        self.assertRedirects(
            response,
            self.detail_url,
        )

        self.assertFalse(
            self.project.memberships.filter(
                user=self.user,
            ).exists()
        )

    def test_leave_closed_project(self):
        self.client.force_login(self.user)

        ProjectMembership.objects.create(
            project=self.closed_project,
            user=self.user,
            role=ProjectMembership.Role.BACKEND,
            status=ProjectMembership.Status.ACCEPTED,
        )

        response = self.client.post(
            self.project_url(
                "leave",
                self.closed_project,
            )
        )

        self.assertEqual(response.status_code, 302)

        self.assertFalse(
            self.closed_project.memberships.exists()
        )

    def test_project_displays_members(self):
        self.create_membership()

        response = self.client.get(self.detail_url)

        self.assertEqual(
            response.context["participants_count"],
            1,
        )

        self.assertContains(
            response,
            self.user.first_name,
        )

    def test_pending_membership_not_counted(self):
        self.create_membership(
            status=ProjectMembership.Status.PENDING,
        )

        response = self.client.get(self.detail_url)

        self.assertEqual(
            response.context["participants_count"],
            0,
        )

    def test_owner_can_see_pending_applications(self):
        membership = self.create_membership(
            status=ProjectMembership.Status.PENDING,
        )

        self.client.force_login(self.owner)

        response = self.client.get(self.detail_url)

        self.assertIn(
            membership,
            response.context["pending_applications"],
        )

    def test_guest_cannot_see_pending_applications(self):
        self.create_membership(
            status=ProjectMembership.Status.PENDING,
        )

        response = self.client.get(self.detail_url)

        self.assertEqual(
            response.context["pending_applications"],
            [],
        )

    def test_owner_can_accept_application(self):
        membership = self.create_membership(
            status=ProjectMembership.Status.PENDING,
        )

        self.client.force_login(self.owner)

        response = self.client.post(
            reverse(
                "projects:application-accept",
                kwargs={
                    "pk": self.project.pk,
                    "membership_id": membership.pk,
                },
            )
        )

        self.assertRedirects(
            response,
            self.detail_url,
        )

        membership.refresh_from_db()

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.ACCEPTED,
        )

    def test_owner_can_reject_application(self):
        membership = self.create_membership(
            status=ProjectMembership.Status.PENDING,
        )

        self.client.force_login(self.owner)

        response = self.client.post(
            reverse(
                "projects:application-reject",
                kwargs={
                    "pk": self.project.pk,
                    "membership_id": membership.pk,
                },
            )
        )

        self.assertRedirects(
            response,
            self.detail_url,
        )

        membership.refresh_from_db()

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.REJECTED,
        )

    def test_other_user_cannot_accept_application(self):
        membership = self.create_membership(
            status=ProjectMembership.Status.PENDING,
        )

        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "projects:application-accept",
                kwargs={
                    "pk": self.project.pk,
                    "membership_id": membership.pk,
                },
            )
        )

        self.assertEqual(response.status_code, 403)

        membership.refresh_from_db()

        self.assertEqual(
            membership.status,
            ProjectMembership.Status.PENDING,
        )

    def test_project_join_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)

        response = client.post(
            self.join_url,
            {
                "role": ProjectMembership.Role.BACKEND,
            },
        )

        self.assertEqual(response.status_code, 403)
