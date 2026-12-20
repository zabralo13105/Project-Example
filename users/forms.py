from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    UserCreationForm,
    AuthenticationForm
)


User = get_user_model()


class RegistrationForm(UserCreationForm):

    email = forms.EmailField(
        label="Электронная почта",
        max_length=254
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")
        labels = {
            "username": "Имя пользователя"
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["password1"].label = "Пароль"
        self.fields["password2"].label = "Повторите пароль"


class LoginForm(AuthenticationForm):

    username = forms.CharField(
        label="Имя пользователя",
        max_length=150
    )

    password = forms.CharField(
        label="Пароль",
        strip=False,
        widget=forms.PasswordInput
    )

    error_messages = {
        "invalid_login": "Неверное имя пользователя или пароль.",
        "inactive": "Учётная запись неактивна."
    }
