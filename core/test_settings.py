import os
from runpy import run_path
from unittest.mock import patch

from decouple import Config
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase


class EnvironmentSettingsTests(SimpleTestCase):
    def load_settings(self, **overrides):
        values = {
            "DJANGO_SECRET_KEY": "test-key",
            "POSTGRES_DB": "test",
            "POSTGRES_USER": "test",
            "POSTGRES_PASSWORD": "test",
            **overrides,
        }
        with (
            patch.dict(os.environ, values, clear=True),
            patch("decouple.config", Config({})),
            patch("sys.argv", ["manage.py", "check"]),
        ):
            return run_path(str(settings.BASE_DIR / "team_finder" / "settings.py"))

    def test_local_defaults(self):
        config = self.load_settings()
        self.assertFalse(config["DEBUG"])
        self.assertEqual(config["ALLOWED_HOSTS"], [".localhost", "127.0.0.1", "[::1]"])
        self.assertTrue(self.load_settings(DJANGO_DEBUG="True")["DEBUG"])

    def test_server_environment(self):
        config = self.load_settings(
            DJANGO_DEBUG="False",
            DJANGO_ALLOWED_HOSTS=" example.org, , www.example.org,",
        )
        self.assertFalse(config["DEBUG"])
        self.assertEqual(config["ALLOWED_HOSTS"], ["example.org", "www.example.org"])

    def test_empty_secret_key(self):
        with self.assertRaisesMessage(ImproperlyConfigured, "DJANGO_SECRET_KEY"):
            self.load_settings(DJANGO_SECRET_KEY="  ")

    def test_unrestricted_or_empty_hosts(self):
        for hosts in ("", " , ", "example.org,*"):
            with (
                self.subTest(hosts=hosts),
                self.assertRaisesMessage(ImproperlyConfigured, "DJANGO_ALLOWED_HOSTS"),
            ):
                self.load_settings(DJANGO_ALLOWED_HOSTS=hosts)
