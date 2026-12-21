from django.db import transaction
from django.utils import timezone

from flights.models import Flight
from .models import Booking


class BookingError(Exception):
    pass


@transaction.atomic
def create_booking(user, flight_id):

    if not user.is_authenticated:
        raise BookingError("Необходимо авторизоваться")

    flight = Flight.objects.select_for_update().filter(
        id=flight_id
    ).first()

    if flight is None:
        raise BookingError("Рейс не найден")

    if flight.status != "scheduled":
        raise BookingError("Рейс недоступен для бронирования")

    if flight.departure_time <= timezone.now():
        raise BookingError("Рейс уже вылетел")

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
