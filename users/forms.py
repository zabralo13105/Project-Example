from django import forms


class RegistrationForm(forms.Form):
    username = forms.CharField(
        label="Имя пользователя",
        max_length=150
    )

    email = forms.EmailField(
        label="Электронная почта",
        max_length=254
    )

    password1 = forms.CharField(
        label="Пароль",
        min_length=8,
        max_length=128,
        strip=False,
        widget=forms.PasswordInput
    )

    password2 = forms.CharField(
        label="Повторите пароль",
        max_length=128,
        strip=False,
        widget=forms.PasswordInput
    )

    def clean(self):
        cleaned_data = super().clean()

        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if password1 and password2 and password1 != password2:
            self.add_error("password2", "Пароли не совпадают.")

        return cleaned_data


class LoginForm(forms.Form):
    username = forms.CharField(
        label="Имя пользователя",
        max_length=150
    )

    password = forms.CharField(
        label="Пароль",
        max_length=128,
        strip=False,
        widget=forms.PasswordInput
    )
