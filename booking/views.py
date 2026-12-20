from django.shortcuts import render, redirect
from django.http import Http404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods, require_POST

from flights.services import get_flight_by_id

from .services import (
    create_booking,
    cancel_booking,
    BookingError
)


@login_required
@require_http_methods(["GET", "POST"])
def booking_preview(request, flight_id):

    flight = get_flight_by_id(flight_id)

    if flight is None:
        raise Http404("Рейс не найден")

    if request.method == "POST":

        try:
            create_booking(
                request.user,
                flight_id
            )

        except BookingError as error:

            messages.error(request, str(error))

            return redirect(
                "booking:preview",
                flight_id=flight_id
            )

        messages.success(
            request,
            "Бронирование успешно создано."
        )

        return redirect("users:account")

    return render(request, "booking/preview.html", {
        "flight": flight,
        "available": flight["available"]
    })


@login_required
@require_POST
def cancel_booking_view(request, booking_id):

    try:
        cancel_booking(
            request.user,
            booking_id
        )

    except BookingError as error:

        messages.error(request, str(error))

    else:

        messages.success(
            request,
            "Бронирование успешно отменено."
        )

    return redirect("users:account")
