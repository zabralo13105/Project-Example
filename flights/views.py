from datetime import date
from django.shortcuts import render
from .services import search_flights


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
