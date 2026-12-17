from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase

from users.forms import ProfileEditForm, RegisterForm
from users.models import User
from users.serializers import UserProfileSerializer


class ProfileValidationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="a@example.org", first_name="А", last_name="Б")
        self.other = User.objects.create(email="b@example.org", phone="+79991234567")

    def editors(self, **data):
        return (
            ProfileEditForm({"first_name": "А", "last_name": "Б", **data}, instance=self.user),
            UserProfileSerializer(self.user, data=data, partial=True),
        )

    def assert_invalid(self, field, value):
        for editor in self.editors(**{field: value}):
            self.assertFalse(editor.is_valid())
            self.assertIn(field, editor.errors)

    def test_normalization_and_own_number(self):
        for editor in self.editors(phone="89991234568"):
            self.assertTrue(editor.is_valid(), editor.errors)
            editor.save()
            self.user.refresh_from_db()
            self.assertEqual(self.user.phone, "+79991234568")

    def test_duplicate(self):
        for phone in ("89991234567", "+79991234567"):
            self.assert_invalid("phone", phone)

    def test_format(self):
        for phone in ("+7 9991234568", "79991234568", "8999123456", "8999123456а"):
            self.assert_invalid("phone", phone)

    def test_clear_phone(self):
        for editor in self.editors(phone=""):
            self.user.phone = "+79991234568"
            self.user.save()
            self.assertTrue(editor.is_valid(), editor.errors)
            editor.save()
            self.assertEqual(User.objects.filter(phone="").count(), 1)
        User.objects.create(email="c@example.org")

    def test_database_constraints(self):
        for phone in ("+79991234567", "89991234568"):
            with self.assertRaises(IntegrityError), transaction.atomic():
                User.objects.filter(pk=self.user.pk).update(phone=phone)

    def test_limits(self):
        for field, limit in (("first_name", 124), ("last_name", 124), ("about", 256)):
            for editor in self.editors(**{field: "я" * limit}):
                self.assertTrue(editor.is_valid(), editor.errors)
            self.assert_invalid(field, "я" * (limit + 1))

    def test_registration_limits(self):
        for field in ("name", "surname"):
            form = RegisterForm({field: "я" * 125})
            self.assertTrue(form.has_error(field, "max_length"))

    def test_github_domain(self):
        self.assert_invalid("github_url", "https://github.com.example.org/user")


class ProfileMigrationTests(TransactionTestCase):
    def test_existing_profiles(self):
        old = [("users", "0002_user_about_user_github_url_alter_user_phone")]
        new = [("users", "0003_profile_validation")]
        latest = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(latest))
        state = MigrationExecutor(connection).migrate(old)
        users = state.apps.get_model("users", "User").objects
        first = users.create(email="first@example.org", phone="+7 (999) 123-45-67")
        second = users.create(email="second@example.org", phone="89991234567")
        try:
            for changes, error in (
                ({}, "Совпадают"),
                ({"phone": "123"}, "Некорректный"),
                ({"phone": "", "about": "я" * 257}, "Слишком длинное"),
            ):
                users.filter(pk=second.pk).update(**changes)
                with self.assertRaisesRegex(ValueError, error):
                    MigrationExecutor(connection).migrate(new)
                self.assertEqual(users.get(pk=first.pk).phone, first.phone)
        finally:
            users.filter(pk=second.pk).update(phone="89991234568", about="")
            MigrationExecutor(connection).migrate(new)
        self.assertEqual(User.objects.get(pk=first.pk).phone, "+79991234567")
        self.assertEqual(User.objects.get(pk=second.pk).phone, "+79991234568")
