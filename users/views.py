from django.shortcuts import render, redirect

from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.http import HttpResponseRedirect
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from booking.models import Booking
from booking.services import can_cancel_booking
from .forms import LoginForm, RegistrationForm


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

    next_url = request.POST.get("next", request.GET.get("next", ""))
    if not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        next_url = ""

    form = LoginForm(
        request,
        data=request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():

        login(request, form.get_user())

        if next_url:
            return HttpResponseRedirect(next_url)
        return redirect("users:account")

    return render(request, "users/auth_form.html", {
        "form": form,
        "title": "Вход в аккаунт",
        "mode": "login",
        "next": next_url,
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

    grouped_bookings = {}
    for booking in bookings:
        key = (booking.itinerary_id, None if booking.itinerary_id else booking.pk)
        grouped_bookings.setdefault(key, []).append(booking)

    now = timezone.now()
    booking_groups = []
    for (itinerary_id, _), segments in grouped_bookings.items():
        if itinerary_id:
            segments.sort(key=lambda booking: booking.segment_order)
        booking_groups.append({
            "itinerary_id": itinerary_id,
            "segments": segments,
            "can_cancel": (
                len(segments) == (2 if itinerary_id else 1)
                and all(can_cancel_booking(booking, now) for booking in segments)
            ),
            "total_price": sum(booking.price for booking in segments),
        })

    return render(request, "users/account.html", {
        "bookings": bookings,
        "booking_groups": booking_groups,
    })
