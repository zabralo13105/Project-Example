from datetime import datetime, time, timedelta

from django.db import connection
from django.utils import timezone

from .services import flight_queryset, flight_to_dict


MIN_CONNECTION = timedelta(hours=1)
MAX_CONNECTION = timedelta(hours=6)


def is_valid_connection(first, second):

    waiting_time = (
        second.departure_time - first.arrival_time
    )

    return (
        first.id != second.id
        and first.arrival_airport == second.departure_airport
        and first.departure_airport != second.arrival_airport
        and first.departure_city.casefold() !=
            second.arrival_city.casefold()
        and MIN_CONNECTION <= waiting_time <= MAX_CONNECTION
    )


def connection_to_dict(first, second):

    first_data = flight_to_dict(first)
    second_data = flight_to_dict(second)

    waiting_time = (
        second.departure_time - first.arrival_time
    )

    airline_names = [
        first.airline.name,
        second.airline.name
    ]

    return {
        "is_connection": True,

        "first_id": first.id,
        "second_id": second.id,

        "first": first_data,
        "second": second_data,

        "flight_number": (
            f"{first.flight_number} + "
            f"{second.flight_number}"
        ),

        "airline": " / ".join(
            dict.fromkeys(airline_names)
        ),

        "airline_names": airline_names,

        "departure_airport": first_data["departure_airport"],
        "arrival_airport": second_data["arrival_airport"],

        "departure_date": first_data["departure_date"],
        "departure_time": first_data["departure_time"],
        "arrival_time": second_data["arrival_time"],

        "arrival_date": timezone.localdate(
            second.arrival_time
        ),

        "transfer_airport": first_data["arrival_airport"],
        "transfer_arrival_at": first.arrival_time,
        "transfer_departure_at": second.departure_time,

        "connection_minutes": int(
            waiting_time.total_seconds() // 60
        ),

        "price": first.price + second.price,

        "seats_available": min(
            first.seats_available,
            second.seats_available
        ),

        "available": (
            first_data["available"]
            and second_data["available"]
        ),

        "cancel_until": min(
            first.cancellation_deadline,
            second.cancellation_deadline
        ),
    }


def search_connecting_flights(
    departure,
    arrival,
    departure_date
):

    start = timezone.make_aware(
        datetime.combine(departure_date, time.min)
    )

    end = timezone.make_aware(
        datetime.combine(
            departure_date + timedelta(days=1),
            time.min
        )
    )

    sql = """
        WITH available_flights AS (

            SELECT f.*

            FROM flights f

            LEFT JOIN bookings b
                ON b.flight_id = f.id
                AND b.status = 'confirmed'

            WHERE f.status = 'scheduled'
                AND f.departure_time > %s

            GROUP BY f.id

            HAVING COUNT(b.id) < f.total_seats
        )

        SELECT f1.id, f2.id

        FROM available_flights f1

        JOIN available_flights f2
            ON f1.arrival_airport = f2.departure_airport

        WHERE f1.departure_time >= %s
            AND f1.departure_time < %s

            AND (
                STRPOS(LOWER(f1.departure_city), LOWER(%s)) > 0
                OR
                STRPOS(LOWER(f1.departure_airport), LOWER(%s)) > 0
            )

            AND (
                STRPOS(LOWER(f2.arrival_city), LOWER(%s)) > 0
                OR
                STRPOS(LOWER(f2.arrival_airport), LOWER(%s)) > 0
            )

            AND f1.id <> f2.id

            AND f1.departure_airport <> f2.arrival_airport

            AND LOWER(f1.departure_city) <>
                LOWER(f2.arrival_city)

            AND f2.departure_time >=
                f1.arrival_time + %s

            AND f2.departure_time <=
                f1.arrival_time + %s

        ORDER BY f1.price + f2.price, f1.id, f2.id
    """

    with connection.cursor() as cursor:

        cursor.execute(
            sql,
            [
                timezone.now(),
                start,
                end,
                departure,
                departure,
                arrival,
                arrival,
                MIN_CONNECTION,
                MAX_CONNECTION
            ]
        )

        pairs = cursor.fetchall()

    flight_ids = {
        flight_id
        for pair in pairs
        for flight_id in pair
    }

    flights = flight_queryset().in_bulk(flight_ids)

    results = []

    for first_id, second_id in pairs:

        first = flights.get(first_id)
        second = flights.get(second_id)

        if first is None or second is None:
            continue

        if not is_valid_connection(first, second):
            continue

        route = connection_to_dict(first, second)

        if route["available"]:
            results.append(route)

    return results
