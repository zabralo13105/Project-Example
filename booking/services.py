from django.db import transaction
from django.utils import timezone

from flights.connections import is_valid_connection
from flights.models import Flight
from flights.services import flight_queryset
from .models import Booking, Itinerary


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
    return _get_validated_segments(first_id, second_id, flight_queryset())


def _get_validated_segments(first_id, second_id, queryset):
    if type(first_id) is not int or type(second_id) is not int:
        raise BookingError("Некорректный идентификатор рейса")

    if first_id == second_id:
        raise BookingError("Для пересадки нужны два разных рейса")

    flights = queryset.in_bulk([first_id, second_id])
    first = flights.get(first_id)
    second = flights.get(second_id)

    now = timezone.now()
    _validate_flight_for_booking(first, now)
    _validate_flight_for_booking(second, now)

    if not is_valid_connection(first, second):
        raise BookingError("Некорректная пересадка")

    return first, second


def _check_availability(user, flight):
    confirmed_bookings = Booking.objects.filter(
        flight=flight,
        status="confirmed"
    )

    if confirmed_bookings.filter(user=user).exists():
        raise BookingError("У вас уже есть бронирование")

    if confirmed_bookings.count() >= flight.total_seats:
        raise BookingError("Нет свободных мест")


def _create_confirmed_booking(user, flight, *, itinerary=None, segment_order=None):
    return Booking.objects.create(
        user=user,
        flight=flight,
        itinerary=itinerary,
        segment_order=segment_order,
        price=flight.price,
        cancel_until=flight.cancellation_deadline,
        status="confirmed"
    )


@transaction.atomic
def create_booking(user, flight_id):

    if not user.is_authenticated:
        raise BookingError("Необходимо авторизоваться")

    flight = Flight.objects.select_for_update().filter(
        id=flight_id
    ).first()

    _validate_flight_for_booking(flight, timezone.now())
    _check_availability(user, flight)
    return _create_confirmed_booking(user, flight)


@transaction.atomic
def create_itinerary(user, first_id, second_id):
    """Book both flights in travel order, or roll back the entire purchase."""
    if not user.is_authenticated:
        raise BookingError("Необходимо авторизоваться")

    # Lock by ID to avoid deadlocks, then validate in travel order.
    flights = Flight.objects.select_for_update().order_by("id")
    segments = _get_validated_segments(first_id, second_id, flights)
    for flight in segments:
        _check_availability(user, flight)

    itinerary = Itinerary.objects.create(user=user)
    for order, flight in enumerate(segments, start=1):
        _create_confirmed_booking(
            user, flight, itinerary=itinerary, segment_order=order
        )

    return itinerary


def _validate_booking_for_cancellation(booking, flight, now):
    if booking.status != "confirmed":
        raise BookingError("Бронирование уже отменено")

    if flight.departure_time <= now:
        raise BookingError("Нельзя отменить бронь после вылета")

    if booking.cancel_until <= now:
        raise BookingError("Срок отмены бронирования истёк")


def can_cancel_booking(booking, now):
    """Check cancellation eligibility for displaying a booking in the account."""
    try:
        _validate_booking_for_cancellation(booking, booking.flight, now)
    except BookingError:
        return False
    return True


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

    if booking.itinerary_id is not None:
        raise BookingError("Маршрут можно отменить только целиком")

    _validate_booking_for_cancellation(booking, flight, timezone.now())
    booking.status = "cancelled"
    booking.save(update_fields=["status"])

    return booking


@transaction.atomic
def cancel_itinerary(user, itinerary_id):
    """Cancel both itinerary bookings in one transaction."""
    if not user.is_authenticated:
        raise BookingError("Необходимо авторизоваться")

    itineraries = Itinerary.objects.filter(pk=itinerary_id, user=user)
    if not itineraries.exists():
        raise BookingError("Маршрут не найден")

    # Read the flight IDs before locking anything to preserve lock order.
    segments = Booking.objects.filter(itinerary_id=itinerary_id)
    flight_ids = list(segments.values_list("flight_id", flat=True))
    flights = Flight.objects.select_for_update().order_by("id").in_bulk(flight_ids)
    itinerary = itineraries.select_for_update().first()
    if itinerary is None:
        raise BookingError("Маршрут не найден")

    bookings = list(segments.select_for_update().order_by("id"))
    if (
        len(bookings) != 2
        or {booking.flight_id for booking in bookings} != flights.keys()
        or any(booking.user_id != user.pk for booking in bookings)
    ):
        raise BookingError("Некорректный состав маршрута")

    now = timezone.now()
    for booking in bookings:
        _validate_booking_for_cancellation(booking, flights[booking.flight_id], now)

    for booking in bookings:
        booking.status = "cancelled"
        booking.save(update_fields=["status"])

    return itinerary
