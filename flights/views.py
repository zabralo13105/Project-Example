from datetime import date
from django.shortcuts import render
from .services import search_flights
from django.http import Http404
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
    departure = request.GET.get("departure_airport", "").strip()
    arrival = request.GET.get("arrival_airport", "").strip()
    departure_date = request.GET.get("departure_date", "")

    flights = []
    error = ""
    searched = bool(request.GET)

    if searched:
        if not departure or not arrival or not departure_date:
            error = "Заполните все поля."

        elif departure.casefold() == arrival.casefold():
            error = "Города отправления и назначения должны различаться."

        else:
            try:
                selected_date = date.fromisoformat(departure_date)

                if selected_date < date.today():
                    error = "Дата вылета не может быть в прошлом."
                else:
                    flights = search_flights(
                        departure,
                        arrival,
                        selected_date
                    )

            except ValueError:
                error = "Некорректная дата вылета."

    context = {
        "departure_airport": departure,
        "arrival_airport": arrival,
        "departure_date": departure_date,
        "flights": flights,
        "searched": searched,
        "error": error,
    }

    return render(request, "flights/home.html", context)
