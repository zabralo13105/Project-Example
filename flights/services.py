from django.db.models import Count, F, Q
from django.utils import timezone

from .models import Airline, Flight


def flight_queryset():

    return Flight.objects.select_related(
        "airline"
    ).annotate(
        booked_seats=Count(
            "bookings",
            filter=Q(bookings__status="confirmed")
        )
    ).annotate(
        seats_available=F("total_seats") - F("booked_seats")
    )


def flight_to_dict(flight):

    departure = timezone.localtime(
        flight.departure_time
    )

    arrival = timezone.localtime(
        flight.arrival_time
    )

    return {
        "id": flight.id,
        "airline": flight.airline.name,
        "flight_number": flight.flight_number,

        "departure_airport": (
            f"{flight.departure_city} "
            f"({flight.departure_airport})"
        ),

        "arrival_airport": (
            f"{flight.arrival_city} "
            f"({flight.arrival_airport})"
        ),

        "departure_date": departure.date(),
        "departure_time": departure.strftime("%H:%M"),
        "arrival_time": arrival.strftime("%H:%M"),

        "price": flight.price,
        "seats_available": flight.seats_available,
        "status": flight.status,

        "available": (
            flight.status == "scheduled"
            and flight.departure_time > timezone.now()
            and flight.seats_available > 0
        ),

        "tariff": flight.get_cancellation_hours_display(),
        "cancel_until": flight.cancellation_deadline,
        "can_cancel": (
            flight.cancellation_deadline > timezone.now()
        ),
    }


def get_flight_by_id(flight_id):

    flight = flight_queryset().filter(
        id=flight_id
    ).first()

    if flight is None:
        return None

    return flight_to_dict(flight)


def search_flights(departure, arrival, departure_date):

    flights = flight_queryset().filter(

        Q(departure_city__icontains=departure) |
        Q(departure_airport__icontains=departure),

        Q(arrival_city__icontains=arrival) |
        Q(arrival_airport__icontains=arrival),

        departure_time__date=departure_date,
        departure_time__gt=timezone.now(),
        status="scheduled",
        seats_available__gt=0

    ).order_by("price", "id")

    return [
        flight_to_dict(flight)
        for flight in flights
    ]


def get_airlines():

    return list(
        Airline.objects.order_by("name")
        .values_list("name", flat=True)
        .distinct()
    )

def filter_flights(
    flights,
    max_price=None,
    airline="",
    departure_period="",
    sort_by="price_asc"
):
    results = []

    for flight in flights:

        if max_price is not None:
            if flight["price"] > max_price:
                continue

        airline_names = flight.get(
            "airline_names",
            [flight["airline"]]
        )

        if airline and any(
            name != airline for name in airline_names
        ):
            continue

        hour = int(flight["departure_time"][:2])

        if departure_period == "morning":
            if not 6 <= hour < 12:
                continue

        elif departure_period == "day":
            if not 12 <= hour < 18:
                continue

        elif departure_period == "evening":
            if not 18 <= hour < 24:
                continue

        elif departure_period == "night":
            if not 0 <= hour < 6:
                continue

        results.append(flight)

    if sort_by == "price_desc":
        results.sort(
            key=lambda flight: flight["price"],
            reverse=True
        )

    elif sort_by == "departure_time":
        results.sort(
            key=lambda flight: flight["departure_time"]
        )

    else:
        results.sort(
            key=lambda flight: flight["price"]
        )

    return results
