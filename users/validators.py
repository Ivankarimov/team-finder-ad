import re

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError


def normalize_phone(value):
    if value == "":
        return ""
    if not value or not re.fullmatch(r"(?:8|\+7)[0-9]{10}", value):
        raise ValidationError("Введите телефон в формате 8XXXXXXXXXX или +7XXXXXXXXXX.")
    return "+7" + value[-10:]


def validate_profile_phone(value, user):
    User = get_user_model()

    phone = normalize_phone(value)
    if phone and User.objects.exclude(pk=user.pk).filter(phone=phone).exists():
        raise ValidationError("Этот номер телефона уже используется.")
    return phone
