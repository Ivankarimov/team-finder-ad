from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from projects.models import Project, ProjectMembership
from users.models import Skill

User = get_user_model()


class UserProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="profile@example.com",
            password="SecurePass!2026",
            first_name="Ivan",
            last_name="Ivanov",
        )

        self.other_user = User.objects.create_user(
            email="other@example.com",
            password="SecurePass!2026",
            first_name="Petr",
            last_name="Petrov",
        )

        self.profile_url = reverse(
            "users:profile",
            kwargs={"user_id": self.user.pk},
        )

        self.edit_url = reverse("users:edit-profile")

        self.profile_data = {
            "first_name": "Alex",
            "last_name": "Ivanov",
            "about": "Backend developer",
            "phone": "+79991234567",
            "github_url": "https://github.com/example",
        }

    def test_public_profile_for_guest(self):
        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "users/user-details.html",
        )
        self.assertContains(response, self.user.email)
        self.assertFalse(response.context["is_owner"])

    def test_public_profile_api_for_guest(self):
        response = self.client.get(f"/api/users/{self.user.pk}/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["first_name"],
            self.user.first_name,
        )
        self.assertNotIn("email", response.json())
        self.assertNotIn("phone", response.json())

    def test_nonexistent_profile(self):
        response = self.client.get(
            reverse(
                "users:profile",
                kwargs={"user_id": 999999},
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_inactive_user_profile(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, 404)

    def test_owner_profile(self):
        self.client.force_login(self.user)

        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["is_owner"])
        self.assertContains(response, self.edit_url)

    def test_other_user_profile(self):
        self.client.force_login(self.other_user)

        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["is_owner"])

    def test_edit_profile_requires_authentication(self):
        response = self.client.get(self.edit_url)

        login_url = reverse("users:login")

        self.assertRedirects(
            response,
            f"{login_url}?next={self.edit_url}",
        )

    def test_edit_profile_page(self):
        self.client.force_login(self.user)

        response = self.client.get(self.edit_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "users/edit_profile.html",
        )
        self.assertEqual(
            response.context["form"].instance,
            self.user,
        )

    def test_update_profile(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.edit_url,
            self.profile_data,
        )

        self.assertRedirects(
            response,
            self.profile_url,
        )

        self.user.refresh_from_db()

        for field, value in self.profile_data.items():
            self.assertEqual(
                getattr(self.user, field),
                value,
            )

    def test_change_email_requires_current_password(self):
        self.client.force_login(self.user)
        for password in ("", "wrong"):
            with self.subTest(password_supplied=bool(password)):
                response = self.client.post(
                    self.edit_url,
                    {
                        **self.profile_data,
                        "email": "changed@example.com",
                        "current_password": password,
                    },
                )
                self.assertIn("current_password", response.context["form"].errors)
                self.user.refresh_from_db()
                self.assertEqual(self.user.email, "profile@example.com")
                self.assertEqual(self.user.first_name, "Ivan")

    def test_change_email_and_login(self):
        self.client.force_login(self.user)
        response = self.client.post(
            self.edit_url,
            {
                **self.profile_data,
                "email": "Changed@Example.com",
                "current_password": "SecurePass!2026",
            },
        )
        self.assertRedirects(response, self.profile_url)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "changed@example.com")
        self.assertTrue(self.client.get(self.profile_url).context["is_owner"])
        self.client.logout()
        self.assertFalse(self.client.login(email="profile@example.com", password="SecurePass!2026"))
        self.assertTrue(self.client.login(email=self.user.email, password="SecurePass!2026"))

    def test_email_validation(self):
        self.client.force_login(self.user)
        for email in ("", "invalid", self.other_user.email.upper()):
            with self.subTest(email=email):
                response = self.client.post(
                    self.edit_url,
                    {
                        **self.profile_data,
                        "email": email,
                        "current_password": "SecurePass!2026",
                    },
                )
                self.assertIn("email", response.context["form"].errors)
                self.user.refresh_from_db()
                self.assertEqual(self.user.email, "profile@example.com")

    def test_unchanged_email_does_not_require_password(self):
        self.client.force_login(self.user)
        response = self.client.post(self.edit_url, {**self.profile_data, "email": self.user.email})
        self.assertRedirects(response, self.profile_url)

    def test_api_email_remains_read_only(self):
        self.client.force_login(self.user)
        response = self.client.patch(
            reverse("my-profile"),
            {"email": "changed@example.com", "current_password": "SecurePass!2026"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["email"], self.user.email)
        self.assertNotIn("current_password", response.json())
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "profile@example.com")

    def test_cannot_edit_other_user(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.edit_url,
            {
                **self.profile_data,
                "id": self.other_user.pk,
            },
        )

        self.assertRedirects(
            response,
            self.profile_url,
        )

        self.other_user.refresh_from_db()

        self.assertEqual(
            self.other_user.first_name,
            "Petr",
        )

    def test_invalid_phone(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.edit_url,
            {
                **self.profile_data,
                "phone": "invalid-phone",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "phone",
            response.context["form"].errors,
        )

    def test_invalid_github_url(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.edit_url,
            {
                **self.profile_data,
                "github_url": "https://example.com/user",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "github_url",
            response.context["form"].errors,
        )

    def test_empty_optional_fields(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.edit_url,
            {
                "first_name": "Ivan",
                "last_name": "Ivanov",
                "about": "",
                "phone": "",
                "github_url": "",
            },
        )

        self.assertRedirects(
            response,
            self.profile_url,
        )

    def test_about_max_length(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.edit_url,
            {
                **self.profile_data,
                "about": "a" * 1001,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "about",
            response.context["form"].errors,
        )

    def test_avatar_upload(self):
        self.client.force_login(self.user)

        image_buffer = BytesIO()

        Image.new(
            "RGB",
            (100, 100),
        ).save(
            image_buffer,
            format="PNG",
        )

        avatar = SimpleUploadedFile(
            "avatar.png",
            image_buffer.getvalue(),
            content_type="image/png",
        )

        with TemporaryDirectory() as media_root, self.settings(MEDIA_ROOT=media_root):
            response = self.client.post(
                self.edit_url,
                {
                    **self.profile_data,
                    "avatar": avatar,
                },
            )

            self.assertRedirects(
                response,
                self.profile_url,
            )

            self.user.refresh_from_db()

            self.assertTrue(self.user.avatar)
            self.assertTrue(self.user.avatar.storage.exists(self.user.avatar.name))

    def test_invalid_avatar(self):
        self.client.force_login(self.user)

        avatar = SimpleUploadedFile(
            "invalid.png",
            b"not an image",
            content_type="image/png",
        )

        response = self.client.post(
            self.edit_url,
            {
                **self.profile_data,
                "avatar": avatar,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "avatar",
            response.context["form"].errors,
        )

    def test_profile_displays_skills(self):
        skill = Skill.objects.create(name="Python")
        self.user.skills.add(skill)

        response = self.client.get(self.profile_url)

        self.assertContains(response, "Python")

    def test_profile_displays_open_projects(self):
        Project.objects.create(
            owner=self.user,
            name="Open project",
            description="Project description",
            status=Project.Status.OPEN,
        )

        response = self.client.get(self.profile_url)

        self.assertContains(
            response,
            "Open project",
        )

    def test_draft_project_hidden_from_guest(self):
        Project.objects.create(
            owner=self.user,
            name="Private draft",
            description="Project description",
            is_draft=True,
            status=Project.Status.CLOSED,
        )

        response = self.client.get(self.profile_url)

        self.assertNotContains(
            response,
            "Private draft",
        )

    def test_owner_can_see_draft_project(self):
        Project.objects.create(
            owner=self.user,
            name="Private draft",
            description="Project description",
            is_draft=True,
            status=Project.Status.CLOSED,
        )

        self.client.force_login(self.user)

        response = self.client.get(self.profile_url)

        self.assertContains(
            response,
            "Private draft",
        )

    def test_only_accepted_memberships_are_counted(self):
        project = Project.objects.create(
            owner=self.user,
            name="Test project",
            description="Project description",
            status=Project.Status.OPEN,
        )

        ProjectMembership.objects.create(
            project=project,
            user=self.other_user,
            role=ProjectMembership.Role.BACKEND,
            status=ProjectMembership.Status.ACCEPTED,
        )

        pending_user = User.objects.create_user(
            email="pending@example.com",
            password="SecurePass!2026",
            first_name="Pending",
            last_name="User",
        )

        ProjectMembership.objects.create(
            project=project,
            user=pending_user,
            role=ProjectMembership.Role.FRONTEND,
            status=ProjectMembership.Status.PENDING,
        )

        response = self.client.get(self.profile_url)

        profile_project = response.context["projects"][0]

        self.assertEqual(
            profile_project.participants_count,
            1,
        )

    def test_update_profile_through_api(self):
        self.client.force_login(self.user)

        response = self.client.patch(
            "/api/users/me/",
            data={
                "about": "Python developer",
                "github_url": "https://github.com/example",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()

        self.assertEqual(
            self.user.about,
            "Python developer",
        )
        self.assertEqual(
            self.user.github_url,
            "https://github.com/example",
        )

    def test_api_rejects_invalid_github_url(self):
        self.client.force_login(self.user)

        response = self.client.patch(
            "/api/users/me/",
            data={
                "github_url": "https://example.com/user",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(
            "github_url",
            response.json(),
        )
