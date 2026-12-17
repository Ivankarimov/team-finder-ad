from typing import ClassVar

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower

from core.constants import GITHUB_URL_MAX_LENGTH

from . import constants
from .avatars import generate_avatar
from .managers import UserManager
from .validators import normalize_phone

github_validator = RegexValidator(
    regex=r"^https://github\.com/[a-zA-Z0-9-]+/?$",
    message="Введите ссылку на профиль GitHub.",
)


class Skill(models.Model):
    """Навык пользователя."""

    name = models.CharField("Название навыка", max_length=constants.SKILL_NAME_MAX_LENGTH)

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

    email = models.EmailField(
        "Электронная почта", max_length=constants.EMAIL_MAX_LENGTH, unique=True
    )
    first_name = models.CharField("Имя", max_length=constants.PERSON_NAME_MAX_LENGTH)
    last_name = models.CharField("Фамилия", max_length=constants.PERSON_NAME_MAX_LENGTH)

    about = models.TextField(
        "О себе",
        max_length=constants.ABOUT_MAX_LENGTH,
        blank=True,
    )

    phone = models.CharField(
        "Телефон",
        max_length=constants.PHONE_MAX_LENGTH,
        blank=True,
    )

    github_url = models.URLField(
        "GitHub",
        max_length=GITHUB_URL_MAX_LENGTH,
        blank=True,
        validators=[github_validator],
    )

    avatar = models.ImageField(
        "Аватар",
        upload_to="avatars/",
        blank=True,
    )

    skills = models.ManyToManyField(
        Skill,
        verbose_name="Навыки",
        blank=True,
        related_name="users",
    )

    date_joined = models.DateTimeField("Дата регистрации", auto_now_add=True)
    is_active = models.BooleanField("Активен", default=True)
    is_staff = models.BooleanField("Доступ в админку", default=False)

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
