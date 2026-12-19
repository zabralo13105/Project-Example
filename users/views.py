from django.shortcuts import render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from .forms import LoginForm, RegistrationForm


@sensitive_post_parameters("password1", "password2")
@require_http_methods(["GET", "POST"])
def register(request):
    form = RegistrationForm(
        request.POST if request.method == "POST" else None
    )

    checked = form.is_valid() if request.method == "POST" else False

    context = {
        "form": form,
        "title": "Регистрация",
        "mode": "register",
        "checked": checked,
    }

    return render(request, "users/auth_form.html", context)


@sensitive_post_parameters("password")
@require_http_methods(["GET", "POST"])
def login_view(request):
    form = LoginForm(
        request.POST if request.method == "POST" else None
    )

    checked = form.is_valid() if request.method == "POST" else False

    context = {
        "form": form,
        "title": "Вход в аккаунт",
        "mode": "login",
        "checked": checked,
    }

    return render(request, "users/auth_form.html", context)


def account(request):
    return render(request, "users/account.html")
