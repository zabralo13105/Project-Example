from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import render

from .forms import FlightFilterForm
from .search import search_routes, validate_search
from .services import get_flight_by_id

def flight_detail(request, flight_id):
    flight = get_flight_by_id(flight_id)

    if flight is None:
        raise Http404("Рейс не найден")

    context = {
        "flight": flight,
    }

    return render(request, "flights/detail.html", context)

def home(request):
    departure = request.GET.get(
        "departure_airport", ""
    ).strip()

    arrival = request.GET.get(
        "arrival_airport", ""
    ).strip()

    departure_date = request.GET.get(
        "departure_date", ""
    )

    searched = bool(request.GET)

    filter_form = FlightFilterForm(
        request.GET if searched else None
    )

    flights = []
    error = ""

    if searched:
        try:
            selected_date = validate_search(
                departure, arrival, departure_date, filter_form
            )
        except ValidationError as validation_error:
            error = validation_error.message
        else:
            flights = search_routes(
                departure, arrival, selected_date, filter_form.cleaned_data
            )

    context = {
        "departure_airport": departure,
        "arrival_airport": arrival,
        "departure_date": departure_date,
        "flights": flights,
        "searched": searched,
        "error": error,
        "filter_form": filter_form,
    }

    return render(request, "flights/home.html", context)
