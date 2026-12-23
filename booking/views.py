from django.shortcuts import render, redirect
from django.http import Http404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods, require_POST

from flights.connections import connection_to_dict
from flights.services import get_flight_by_id

from .services import (
    BookingError,
    create_booking,
    cancel_booking,
    create_itinerary,
    cancel_itinerary,
    validate_itinerary_segments,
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


@login_required
@require_http_methods(["GET", "POST"])
def itinerary_preview(request, first_id, second_id):
    if request.method == "POST":
        try:
            create_itinerary(request.user, first_id, second_id)
        except BookingError as error:
            messages.error(request, str(error))
            return redirect("booking:itinerary_preview", first_id, second_id)

        messages.success(request, "Маршрут успешно забронирован.")
        return redirect("users:account")

    try:
        first, second = validate_itinerary_segments(first_id, second_id)
    except BookingError as error:
        return render(request, "booking/preview.html", {
            "itinerary_error": str(error),
        }, status=404)

    route = connection_to_dict(first, second)
    return render(request, "booking/preview.html", {
        "route": route,
        "segments": (first, second),
        "available": route["available"],
    })


@login_required
@require_POST
def cancel_itinerary_view(request, itinerary_id):
    try:
        cancel_itinerary(request.user, itinerary_id)
    except BookingError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Маршрут успешно отменён.")

    return redirect("users:account")
