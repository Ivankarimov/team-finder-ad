from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from django.contrib.auth.password_validation import validate_password

from .models import User
from .validators import validate_profile_phone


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
        max_length=124,
    )
    surname = forms.CharField(
        label="Фамилия",
        max_length=124,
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


class ProfileEditForm(forms.ModelForm):
    email = forms.EmailField(label="Email", required=False)
    current_password = forms.CharField(
        label="Текущий пароль для смены email",
        required=False,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    class Meta:
        model = User
        fields = (
            "first_name",
            "last_name",
            "about",
            "email",
            "phone",
            "github_url",
            "avatar",
        )

        labels = {
            "first_name": "Имя",
            "last_name": "Фамилия",
            "about": "О себе",
            "phone": "Телефон",
            "github_url": "GitHub",
            "avatar": "Аватар",
        }

        widgets = {
            "first_name": forms.TextInput(
                attrs={"placeholder": "Введите имя"}
            ),
            "last_name": forms.TextInput(
                attrs={"placeholder": "Введите фамилию"}
            ),
            "about": forms.Textarea(
                attrs={
                    "placeholder": "Расскажите о себе",
                    "rows": 5,
                }
            ),
            "phone": forms.TextInput(
                attrs={
                    "placeholder": "+79991234567",
                    "type": "tel",
                }
            ),
            "github_url": forms.URLInput(
                attrs={
                    "placeholder": "https://github.com/username",
                }
            ),
            "avatar": forms.FileInput(
                attrs={
                    "accept": "image/*",
                    "style": "display: none;",
                }
            ),
        }

    def clean_email(self):
        if self.add_prefix("email") not in self.data:
            return self.instance.email
        email = self.cleaned_data["email"].lower()
        if not email:
            raise forms.ValidationError("Укажите email.")
        if email == self.instance.email.lower():
            return self.instance.email
        if User.objects.exclude(pk=self.instance.pk).filter(email__iexact=email).exists():
            raise forms.ValidationError("Пользователь с таким email уже существует.")
        return email

    def clean(self):
        data = super().clean()
        email = data.get("email")
        if email and email != self.instance.email:
            password = data.get("current_password")
            if not password or not self.instance.check_password(password):
                self.add_error("current_password", "Для смены email введите верный текущий пароль.")
                data.pop("email")
        return data

    def clean_phone(self):
        return validate_profile_phone(self.cleaned_data["phone"], self.instance)

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")

        if avatar and avatar.size > 5 * 1024 * 1024:
            raise forms.ValidationError(
                "Размер изображения не должен превышать 5 МБ."
            )

        return avatar
