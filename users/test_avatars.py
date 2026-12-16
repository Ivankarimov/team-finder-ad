from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import User


class AvatarTests(TestCase):
    def setUp(self):
        self.media = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(self.settings(MEDIA_ROOT=self.media))
        self.data = {
            "name": "Яна",
            "surname": "Орлова",
            "email": "yana@example.org",
            "password": "AnotherPass!2026",
        }

    def test_registration(self):
        response = self.client.post(reverse("users:register"), self.data)
        self.assertRedirects(response, reverse("users:login"))
        user = User.objects.get(email=self.data["email"])
        self.assertRegex(user.avatar.name, r"^avatars/[0-9a-f]{32}\.png$")
        with user.avatar.open() as file, Image.open(file) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.size, (256, 256))
            self.assertIn((255, 255, 255), image.getdata())

    def test_cyrillic_initial(self):
        def mask(name):
            user = User.objects.create_user(email=f"{name}@example.org", first_name=name)
            with user.avatar.open() as file, Image.open(file) as image:
                return image.convert("L").point(lambda x: x > 200).tobytes()

        self.assertEqual(mask("ёлка"), mask("Ёж"))
        self.assertNotEqual(mask("Яна"), mask("Юлия"))

    def test_invalid_registration(self):
        self.client.post(reverse("users:register"), {**self.data, "password": "123"})
        self.assertFalse(User.objects.exists())
        self.assertFalse(list(self.media.iterdir()))

    def test_failed_insert_leaves_no_extra_file(self):
        user = User.objects.create_user(email=self.data["email"], first_name="Яна")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(email=user.email, first_name="Яна")
        self.assertEqual(list(self.media.rglob("*.png")), [Path(user.avatar.path)])

    def test_uploaded_avatar_preserved(self):
        source = User.objects.create_user(email="source@example.org", first_name="Олег")
        with source.avatar.open() as file:
            content = file.read()
        user = User.objects.create_user(
            email=self.data["email"], avatar=ContentFile(content, name="custom.png")
        )
        user.first_name = "Яна"
        user.save()
        self.assertEqual(user.avatar.name, "avatars/custom.png")
        with user.avatar.open() as file:
            self.assertEqual(file.read(), content)

    def test_existing_user_without_avatar(self):
        user = User.objects.create_superuser(email=self.data["email"], password="test")
        self.assertTrue(user.avatar)
        user.avatar.delete(save=False)
        user.save()
        user.refresh_from_db()
        self.assertFalse(user.avatar)
