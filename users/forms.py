from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from django.contrib.auth.password_validation import validate_password

from .models import User


class CustomUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("email",)


class CustomUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"


class RegisterForm(forms.Form):
    name = forms.CharField(
        label="Имя",
        max_length=150,
    )
    surname = forms.CharField(
        label="Фамилия",
        max_length=150,
    )
    email = forms.EmailField(
        label="Email",
        max_length=254,
    )
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput,
        strip=False,
    )

    def clean_email(self):
        email = self.cleaned_data["email"].lower()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Пользователь с таким email уже существует."
            )

        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")

        if password:
            user = User(
                email=cleaned_data.get("email", ""),
                first_name=cleaned_data.get("name", ""),
                last_name=cleaned_data.get("surname", ""),
            )

            try:
                validate_password(password, user=user)
            except forms.ValidationError as error:
                self.add_error("password", error)

        return cleaned_data

    def save(self):
        return User.objects.create_user(
            email=self.cleaned_data["email"],
            password=self.cleaned_data["password"],
            first_name=self.cleaned_data["name"],
            last_name=self.cleaned_data["surname"],
        )


class LoginForm(forms.Form):
    email = forms.EmailField(
        label="Email",
        max_length=254,
    )
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput,
        strip=False,
    )

    def __init__(self, *args, request=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request
        self.user = None

    def clean(self):
        cleaned_data = super().clean()

        email = cleaned_data.get("email")
        password = cleaned_data.get("password")

        if email and password:
            self.user = authenticate(
                request=self.request,
                email=email.lower(),
                password=password,
            )

            if self.user is None:
                raise forms.ValidationError(
                    "Неверный email или пароль."
                )

        return cleaned_data

    def get_user(self):
        return self.user
