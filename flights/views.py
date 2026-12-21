from .connections import search_connecting_flights
from datetime import date
from django.shortcuts import render
from .services import search_flights
from django.http import Http404
from .services import get_flight_by_id
from .forms import FlightFilterForm
from .services import filter_flights
from django.utils import timezone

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

        if not departure or not arrival or not departure_date:
            error = "Заполните все поля поиска."

        elif departure.casefold() == arrival.casefold():
            error = "Города отправления и назначения должны различаться."

        elif not filter_form.is_valid():
            error = "Проверьте параметры фильтрации."

        else:
            try:
                selected_date = date.fromisoformat(departure_date)

            except ValueError:
                error = "Некорректная дата вылета."

            else:
                if selected_date < timezone.localdate():
                    error = "Дата вылета не может быть в прошлом."

                else:
                    flights = search_flights(
                        departure,
                        arrival,
                        selected_date
                    )

                    flights += search_connecting_flights(
                        departure,
                        arrival,
                        selected_date
                    )

                    filters = filter_form.cleaned_data

                    flights = filter_flights(
                        flights,
                        max_price=filters["max_price"],
                        airline=filters["airline"],
                        departure_period=filters["departure_period"],
                        sort_by=filters["sort_by"]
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
