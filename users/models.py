from typing import ClassVar

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower

from .avatars import generate_avatar
from .validators import normalize_phone

github_validator = RegexValidator(
    regex=r"^https://github\.com/[a-zA-Z0-9-]+/?$",
    message="Введите ссылку на профиль GitHub.",
)


class UserManager(BaseUserManager):
    """Менеджер для создания пользователей."""

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")

        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)

        return user

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if not extra_fields["is_staff"]:
            raise ValueError("Superuser must have is_staff=True")

        if not extra_fields["is_superuser"]:
            raise ValueError("Superuser must have is_superuser=True")

        return self.create_user(email, password, **extra_fields)


class Skill(models.Model):
    """Навык пользователя."""

    NAME_MAX_LENGTH = 124
    name = models.CharField(max_length=NAME_MAX_LENGTH)

    @classmethod
    def get_or_create_by_name(cls, name):
        name = name.strip()
        matching = cls.objects.alias(key=Lower("name")).filter(key=Lower(models.Value(name)))
        return matching.get_or_create(defaults={"name": name})

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        return super().save(*args, **kwargs)

    class Meta:
        ordering: ClassVar[list[str]] = ["name"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(Lower("name"), name="unique_skill_name_lower"),
            models.CheckConstraint(
                condition=~models.Q(name__regex=r"^\s|\s$|^$"),
                name="skill_name_not_blank_or_padded",
            ),
        ]
        verbose_name = "Навык"
        verbose_name_plural = "Навыки"

    def __str__(self):
        return self.name


class User(AbstractBaseUser, PermissionsMixin):
    """Пользователь платформы Team Finder."""

    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=124)
    last_name = models.CharField(max_length=124)

    about = models.TextField(
        max_length=256,
        blank=True,
    )

    phone = models.CharField(
        max_length=12,
        blank=True,
    )

    github_url = models.URLField(
        max_length=255,
        blank=True,
        validators=[github_validator],
    )

    avatar = models.ImageField(
        upload_to="avatars/",
        blank=True,
    )

    skills = models.ManyToManyField(
        Skill,
        blank=True,
        related_name="users",
    )

    date_joined = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = ["first_name", "last_name"]

    class Meta:
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["phone"], condition=~models.Q(phone=""), name="unique_nonempty_phone"
            ),
            models.CheckConstraint(
                condition=models.Q(phone="") | models.Q(phone__regex=r"^\+7[0-9]{10}$"),
                name="canonical_phone",
            ),
        ]
        ordering: ClassVar[list[str]] = ["id"]
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"

    def clean(self):
        super().clean()
        if self.phone:
            try:
                self.phone = normalize_phone(self.phone)
            except ValidationError as error:
                raise ValidationError({"phone": error}) from error

    def save(self, *args, **kwargs):
        self.phone = normalize_phone(self.phone)
        if not self._state.adding or self.avatar:
            return super().save(*args, **kwargs)

        avatar = generate_avatar(self.first_name)
        self.avatar.save(avatar.name, avatar, save=False)
        try:
            return super().save(*args, **kwargs)
        except Exception:
            self.avatar.delete(save=False)
            raise

    def __str__(self):
        return self.email
