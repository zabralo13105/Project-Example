from django.shortcuts import render


def home(request):
    departure_airport = request.GET.get("departure_airport", "")
    arrival_airport = request.GET.get("arrival_airport", "")
    departure_date = request.GET.get("departure_date", "")

    context = {
        "departure_airport": departure_airport,
        "arrival_airport": arrival_airport,
        "departure_date": departure_date,
    }

    return render(request, "flights/home.html")
