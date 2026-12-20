from django.shortcuts import render, redirect

from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction

from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from booking.models import Booking
from .forms import LoginForm, RegistrationForm
from django.utils import timezone


@sensitive_post_parameters("password1", "password2")
@require_http_methods(["GET", "POST"])
def register(request):

    if request.user.is_authenticated:
        return redirect("users:account")

    form = RegistrationForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():

        try:
            with transaction.atomic():
                form.save()

        except IntegrityError:
            form.add_error(
                None,
                "Пользователь с таким именем или почтой уже существует."
            )

        else:
            return redirect("users:login")

    return render(request, "users/auth_form.html", {
        "form": form,
        "title": "Регистрация",
        "mode": "register"
    })


@sensitive_post_parameters("password")
@require_http_methods(["GET", "POST"])
def login_view(request):

    if request.user.is_authenticated:
        return redirect("users:account")

    form = LoginForm(
        request,
        data=request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():

        login(request, form.get_user())

        return redirect("users:account")

    return render(request, "users/auth_form.html", {
        "form": form,
        "title": "Вход в аккаунт",
        "mode": "login"
    })


@require_POST
def logout_view(request):

    logout(request)

    return redirect("home")


@login_required
def account(request):

    bookings = Booking.objects.filter(
        user=request.user
    ).select_related(
        "flight",
        "flight__airline"
    ).order_by("-booking_date")

    return render(request, "users/account.html", {
        "bookings": bookings,
        "now": timezone.now()
    })
