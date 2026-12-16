from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


User = get_user_model()


class UserAuthenticationTests(TestCase):
    def setUp(self):
        self.password = "SecurePass!2026"

        self.user = User.objects.create_user(
            email="auth@example.com",
            password=self.password,
            first_name="Ivan",
            last_name="Ivanov",
        )

        self.register_url = reverse("users:register")
        self.login_url = reverse("users:login")
        self.logout_url = reverse("users:logout")
        self.change_password_url = reverse(
            "users:change-password"
        )

        self.register_data = {
            "name": "Petr",
            "surname": "Petrov",
            "email": "new@example.com",
            "password": "AnotherPass!2026",
        }

    def test_register_page(self):
        response = self.client.get(self.register_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "users/register.html",
        )

    def test_register_user(self):
        response = self.client.post(
            self.register_url,
            self.register_data,
        )

        self.assertRedirects(response, self.login_url)

        user = User.objects.get(email="new@example.com")

        self.assertEqual(user.first_name, "Petr")
        self.assertEqual(user.last_name, "Petrov")
        self.assertTrue(
            user.check_password("AnotherPass!2026")
        )
        self.assertNotEqual(
            user.password,
            self.register_data["password"],
        )
        self.assertNotIn(
            "_auth_user_id",
            self.client.session,
        )

    def test_register_duplicate_email(self):
        data = {
            **self.register_data,
            "email": self.user.email,
        }

        response = self.client.post(
            self.register_url,
            data,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "email",
            response.context["form"].errors,
        )
        self.assertEqual(
            User.objects.filter(
                email=self.user.email
            ).count(),
            1,
        )

    def test_register_duplicate_email_case_insensitive(self):
        data = {
            **self.register_data,
            "email": self.user.email.upper(),
        }

        response = self.client.post(
            self.register_url,
            data,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "email",
            response.context["form"].errors,
        )

    def test_register_invalid_email(self):
        data = {
            **self.register_data,
            "email": "invalid-email",
        }

        response = self.client.post(
            self.register_url,
            data,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "email",
            response.context["form"].errors,
        )

    def test_register_weak_password(self):
        data = {
            **self.register_data,
            "password": "123",
        }

        response = self.client.post(
            self.register_url,
            data,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "password",
            response.context["form"].errors,
        )
        self.assertFalse(
            User.objects.filter(
                email=data["email"]
            ).exists()
        )

    def test_register_missing_required_field(self):
        data = {
            **self.register_data,
            "name": "",
        }

        response = self.client.post(
            self.register_url,
            data,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "name",
            response.context["form"].errors,
        )

    def test_login_page(self):
        response = self.client.get(self.login_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "users/login.html",
        )

    def test_login_success(self):
        response = self.client.post(
            self.login_url,
            {
                "email": self.user.email,
                "password": self.password,
            },
        )

        self.assertRedirects(
            response,
            "/projects/list",
            fetch_redirect_response=False,
        )

        self.assertEqual(
            self.client.session["_auth_user_id"],
            str(self.user.pk),
        )

    def test_login_invalid_password(self):
        response = self.client.post(
            self.login_url,
            {
                "email": self.user.email,
                "password": "wrong-password",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            response.context["form"].non_field_errors()
        )
        self.assertNotIn(
            "_auth_user_id",
            self.client.session,
        )

    def test_login_inactive_user(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.client.post(
            self.login_url,
            {
                "email": self.user.email,
                "password": self.password,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(
            "_auth_user_id",
            self.client.session,
        )

    def test_login_safe_next_url(self):
        response = self.client.post(
            self.login_url,
            {
                "email": self.user.email,
                "password": self.password,
                "next": self.change_password_url,
            },
        )

        self.assertRedirects(
            response,
            self.change_password_url,
        )

    def test_login_external_next_url(self):
        response = self.client.post(
            self.login_url,
            {
                "email": self.user.email,
                "password": self.password,
                "next": "https://example.com/",
            },
        )

        self.assertRedirects(
            response,
            "/projects/list",
            fetch_redirect_response=False,
        )

    def test_authenticated_user_cannot_register(self):
        self.client.force_login(self.user)

        response = self.client.get(self.register_url)

        self.assertRedirects(
            response,
            "/projects/list",
            fetch_redirect_response=False,
        )

    def test_logout(self):
        self.client.force_login(self.user)

        response = self.client.post(self.logout_url)

        self.assertRedirects(response, reverse("projects:list"))
        self.assertNotIn(
            "_auth_user_id",
            self.client.session,
        )

    def test_logout_get_not_allowed(self):
        self.client.force_login(self.user)

        response = self.client.get(self.logout_url)

        self.assertEqual(response.status_code, 405)
        self.assertIn(
            "_auth_user_id",
            self.client.session,
        )

    def test_change_password_requires_authentication(self):
        response = self.client.get(
            self.change_password_url
        )

        self.assertRedirects(
            response,
            f"{self.login_url}?next={self.change_password_url}",
        )

    def test_change_password_page(self):
        self.client.force_login(self.user)

        response = self.client.get(
            self.change_password_url
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "users/change_password.html",
        )

    def test_change_password_success(self):
        self.client.force_login(self.user)
        new_password = "NewSecurePass!2026"

        response = self.client.post(
            self.change_password_url,
            {
                "old_password": self.password,
                "new_password1": new_password,
                "new_password2": new_password,
            },
        )

        self.assertRedirects(
            response,
            f"/users/{self.user.pk}/",
            fetch_redirect_response=False,
        )

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password(new_password)
        )
        self.assertFalse(
            self.user.check_password(self.password)
        )

        response = self.client.get(
            self.change_password_url
        )

        self.assertEqual(response.status_code, 200)

    def test_change_password_invalid_old_password(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.change_password_url,
            {
                "old_password": "wrong-password",
                "new_password1": "NewSecurePass!2026",
                "new_password2": "NewSecurePass!2026",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "old_password",
            response.context["form"].errors,
        )

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password(self.password)
        )

    def test_change_password_mismatch(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.change_password_url,
            {
                "old_password": self.password,
                "new_password1": "NewSecurePass!2026",
                "new_password2": "DifferentPass!2026",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "new_password2",
            response.context["form"].errors,
        )

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password(self.password)
        )

    def test_session_authentication_in_api(self):
        self.client.post(
            self.login_url,
            {
                "email": self.user.email,
                "password": self.password,
            },
        )

        response = self.client.get("/api/users/me/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["email"],
            self.user.email,
        )
