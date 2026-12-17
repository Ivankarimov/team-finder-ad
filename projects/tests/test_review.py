from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from projects.forms import ProjectForm
from projects.models import Project, ProjectMembership
from projects.services import accept_application, apply_to_project
from projects.web_services import join_project, leave_project

User = get_user_model()


class ReviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(email="author@example.org")
        cls.user = User.objects.create_user(email="member@example.org")
        cls.project = Project.objects.create(name="Идея", owner=cls.owner)

    def test_project_form_matches_model(self):
        form = ProjectForm()
        self.assertEqual(form.fields["name"].widget.attrs["maxlength"], "200")
        self.assertFalse(form.fields["description"].required)
        self.assertFalse(form.fields["github_url"].required)
        self.assertEqual(form.fields["status"].initial, "open")
        self.assertEqual(
            list(form.fields["status"].choices), [("open", "Open"), ("closed", "Closed")]
        )
        self.assertEqual(Project._meta.get_field("status").max_length, 6)

    def test_participants_track_membership(self):
        project = self.project
        request = apply_to_project(project=project, user=self.user, role="BACKEND")
        self.assertFalse(project.participants.exists())
        accept_application(membership=request, actor=self.owner)
        self.assertEqual(self.user.participated_projects.get(), project)
        self.assertEqual(project.participants.get(), self.user)
        leave_project(project=project, user=self.user)
        self.assertFalse(project.participants.exists())
        join_project(project=project, user=self.user, role="OTHER")
        self.assertEqual(project.participants.get(), self.user)

    def test_api_publication(self):
        api = APIClient()
        api.force_authenticate(self.owner)
        response = api.post(
            reverse("project-list-create"),
            {
                "name": "API",
                "status": "open",
                "is_draft": False,
                "owner": self.user.pk,
                "github_url": "https://github.com/example/api",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["owner"], self.owner.pk)
        self.assertTrue(response.data["is_draft"])
        self.assertEqual(response.data["status"], "closed")
        self.assertEqual(response.data["description"], "")
        self.assertEqual(response.data["github_url"], "https://github.com/example/api")
        pk = response.data["id"]
        url = reverse("project-detail", args=[pk])
        self.assertEqual(
            api.patch(url, {"github_url": "https://github.com.fake.org/x"}).status_code, 400
        )
        self.assertEqual(api.patch(url, {"github_url": ""}).data["github_url"], "")
        api.post(reverse("project-open", args=[pk]))
        api.force_authenticate(self.user)
        self.assertFalse(api.get(url).data["is_draft"])

    def test_html_github(self):
        self.client.force_login(self.owner)
        data = {"name": "Сайт", "status": "open", "github_url": "https://github.com/example/site"}
        response = self.client.post(reverse("projects:create"), data)
        project = Project.objects.get(name="Сайт")
        self.assertRedirects(response, project.get_absolute_url())
        self.assertContains(self.client.get(project.get_absolute_url()), data["github_url"])
        url = reverse("projects:edit", args=[project.pk])
        self.assertContains(self.client.get(url), data["github_url"])
        self.client.post(url, {**data, "github_url": "", "status": "closed"})
        project.refresh_from_db()
        self.assertEqual(
            (project.github_url, project.status, project.is_draft), ("", "closed", False)
        )

    def test_admin(self):
        admin = User.objects.create_superuser(email="admin@example.org", password="test")
        self.client.force_login(admin)
        self.assertContains(self.client.get(reverse("admin:index")), "Пользователи")
        page = self.client.get(reverse("admin:projects_project_change", args=[self.project.pk]))
        self.assertContains(page, "Название проекта")
        self.assertContains(page, "GitHub проекта")
        self.assertContains(page, "Смотреть на сайте")
        self.assertContains(page, 'class="viewsitelink"')
        self.assertEqual(
            self.project.get_absolute_url(), reverse("projects:detail", args=[self.project.pk])
        )
        self.assertTrue(
            self.client.get(page.context["absolute_url"]).url.endswith(
                self.project.get_absolute_url()
            )
        )

    def test_empty_submission(self):
        for route in [
            "users:register",
            "users:login",
            "projects:create",
            "users:edit-profile",
            "users:change-password",
        ]:
            if route == "projects:create":
                self.client.force_login(self.owner)
            url = reverse(route)
            self.assertFalse(self.client.get(url).context["form"].is_bound)
            self.assertTrue(self.client.post(url, {}).context["form"].errors)


class PublicationMigrationTests(TransactionTestCase):
    def test_legacy_projects_and_members(self):
        latest = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(latest))
        apps = (
            MigrationExecutor(connection)
            .migrate(
                [
                    ("projects", "0002_alter_project_options_and_more"),
                    ("users", "0004_skill_uniqueness"),
                ]
            )
            .apps
        )
        users = apps.get_model("users", "User").objects
        owner = users.create(email="owner@example.org")
        for status in ("DRAFT", "OPEN", "CLOSED"):
            project = apps.get_model("projects", "Project").objects.create(
                title=status, status=status, owner=owner, description="Текст"
            )
        for status in ("PENDING", "REJECTED", "ACCEPTED"):
            apps.get_model("projects", "ProjectMembership").objects.create(
                project=project,
                user=users.create(email=f"{status}@example.org"),
                role="DESIGNER",
                status=status,
            )
        MigrationExecutor(connection).migrate(latest)
        self.assertCountEqual(
            Project.objects.values_list("name", "status", "is_draft"),
            [("DRAFT", "closed", True), ("OPEN", "open", False), ("CLOSED", "closed", False)],
        )
        self.assertEqual(Project.objects.filter(owner_id=owner.pk, description="Текст").count(), 3)
        self.assertEqual(ProjectMembership.objects.filter(role="DESIGNER").count(), 3)
        self.assertEqual(
            Project.objects.get(pk=project.pk).participants.get().email, "ACCEPTED@example.org"
        )
