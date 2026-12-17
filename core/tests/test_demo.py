from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from projects.models import Project
from users.models import User


class DemoTests(TestCase):
    def test_demo_can_be_repeated(self):
        for _ in range(2):
            call_command("seed_demo", stdout=StringIO())
        self.assertEqual(User.objects.count(), 3)
        for user in User.objects.all():
            self.assertFalse(user.has_usable_password())
            self.assertEqual(user.skills.count(), 1)
            self.assertEqual(user.owned_projects.get().status, Project.Status.OPEN)

    def test_existing_account_is_untouched(self):
        user = User.objects.create_user(email="TEAM-FINDER-DEMO-1@example.invalid")
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(User.objects.count(), 3)
        self.assertFalse(user.owned_projects.exists())
        self.assertFalse(user.skills.exists())
