from datetime import date

from django.shortcuts import render
from django.http import Http404
from django.views.decorators.http import require_http_methods

from flights.services import get_flight_by_id


@require_http_methods(["GET", "POST"])
def booking_preview(request, flight_id):
    flight = get_flight_by_id(flight_id)

    if flight is None:
        raise Http404("Рейс не найден")

    available = (
        flight["seats_available"] > 0
        and flight["departure_date"] >= date.today()
    )

    context = {
        "flight": flight,
        "available": available,
        "checked": request.method == "POST",
    }

    return render(request, "booking/preview.html", context)
