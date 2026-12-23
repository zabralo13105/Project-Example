from django.db import transaction
from django.utils import timezone

from flights.connections import is_valid_connection
from flights.models import Flight
from .models import Booking


class BookingError(Exception):
    pass


def _validate_flight_for_booking(flight, now):
    if flight is None:
        raise BookingError("Рейс не найден")

    if flight.status != "scheduled":
        raise BookingError("Рейс недоступен для бронирования")

    if flight.departure_time <= now:
        raise BookingError("Рейс уже вылетел")


def validate_itinerary_segments(first_id, second_id):
    """Return both flights in travel order without reserving seats."""
    if type(first_id) is not int or type(second_id) is not int:
        raise BookingError("Некорректный идентификатор рейса")

    if first_id == second_id:
        raise BookingError("Для пересадки нужны два разных рейса")

    flights = Flight.objects.in_bulk([first_id, second_id])
    first = flights.get(first_id)
    second = flights.get(second_id)

    now = timezone.now()
    _validate_flight_for_booking(first, now)
    _validate_flight_for_booking(second, now)

    if not is_valid_connection(first, second):
        raise BookingError("Некорректная пересадка")

    return first, second


@transaction.atomic
def create_booking(user, flight_id):

    if not user.is_authenticated:
        raise BookingError("Необходимо авторизоваться")

    flight = Flight.objects.select_for_update().filter(
        id=flight_id
    ).first()

    _validate_flight_for_booking(flight, timezone.now())

    confirmed_bookings = Booking.objects.filter(
        flight=flight,
        status="confirmed"
    )

    if confirmed_bookings.filter(user=user).exists():
        raise BookingError("У вас уже есть бронирование")

    if confirmed_bookings.count() >= flight.total_seats:
        raise BookingError("Нет свободных мест")

    return Booking.objects.create(
        user=user,
        flight=flight,
        price=flight.price,
	cancel_until=flight.cancellation_deadline,
        status="confirmed"
    )


@transaction.atomic
def cancel_booking(user, booking_id):

    if not user.is_authenticated:
        raise BookingError("Необходимо авторизоваться")

    flight_id = Booking.objects.filter(
        id=booking_id,
        user=user
    ).values_list("flight_id", flat=True).first()

    if flight_id is None:
        raise BookingError("Бронирование не найдено")

    flight = Flight.objects.select_for_update().filter(
        id=flight_id
    ).first()

    if flight is None:
        raise BookingError("Рейс не найден")

    booking = Booking.objects.select_for_update().filter(
        id=booking_id,
        user=user,
        flight=flight
    ).first()

    if booking is None:
        raise BookingError("Бронирование не найдено")

    if booking.status != "confirmed":
        raise BookingError("Бронирование уже отменено")

    now = timezone.now()

    if flight.departure_time <= now:
        raise BookingError(
            "Нельзя отменить бронь после вылета"
        )

    if booking.cancel_until <= now:
        raise BookingError(
            "Срок отмены бронирования истёк"
        )

    booking.status = "cancelled"
    booking.save(update_fields=["status"])

    return booking
