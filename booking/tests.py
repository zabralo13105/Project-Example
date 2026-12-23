from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from django.db import IntegrityError, connections, transaction
from django.db.models.deletion import ProtectedError
from django.test import TransactionTestCase
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone

from flights.models import Airline, Flight
from .models import Booking, Itinerary
from .services import (
    create_booking,
    create_itinerary,
    cancel_booking,
    validate_itinerary_segments,
    BookingError
)


User = get_user_model()


def create_test_data():

    alex = User.objects.create_user(
        username="alex",
        email="alex@example.com"
    )

    maria = User.objects.create_user(
        username="maria",
        email="maria@example.com"
    )

    airline = Airline.objects.create(
        name="Demo Air",
        country="Россия",
        code="DA"
    )

    departure = timezone.now() + timedelta(days=1)

    flight = Flight.objects.create(
        airline=airline,
        flight_number="DA101",
        departure_city="Москва",
        departure_airport="SVO",
        arrival_city="Казань",
        arrival_airport="KZN",
        departure_time=departure,
        arrival_time=departure + timedelta(hours=2),
        price=Decimal("7500.00"),
        total_seats=1,
        status="scheduled"
    )

    return alex, maria, flight


def create_connecting_flight(first):
    departure = first.arrival_time + timedelta(hours=2)
    return Flight.objects.create(
        airline=first.airline,
        flight_number="DA102",
        departure_city=first.arrival_city,
        departure_airport=first.arrival_airport,
        arrival_city="Санкт-Петербург",
        arrival_airport="LED",
        departure_time=departure,
        arrival_time=departure + timedelta(hours=2),
        price=Decimal("4000.00"),
        total_seats=1,
        cancellation_hours=24
    )


class BookingTests(TestCase):

    def setUp(self):
        self.alex, self.maria, self.flight = create_test_data()

    def test_create_booking(self):

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        self.assertEqual(booking.status, "confirmed")
        self.assertEqual(booking.price, self.flight.price)

    def test_duplicate_booking(self):

        create_booking(self.alex, self.flight.id)

        with self.assertRaisesMessage(
            BookingError,
            "У вас уже есть бронирование"
        ):
            create_booking(self.alex, self.flight.id)

    def test_full_flight(self):

        create_booking(self.alex, self.flight.id)

        with self.assertRaisesMessage(
            BookingError,
            "Нет свободных мест"
        ):
            create_booking(self.maria, self.flight.id)

    def test_cancel_booking(self):

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        cancel_booking(self.alex, booking.id)

        booking.refresh_from_db()

        self.assertEqual(booking.status, "cancelled")

        new_booking = create_booking(
            self.maria,
            self.flight.id
        )

        self.assertEqual(
            new_booking.status,
            "confirmed"
        )

    def test_cancel_another_user_booking(self):

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        with self.assertRaises(BookingError):
            cancel_booking(self.maria, booking.id)

    def test_cancelled_flight(self):

        self.flight.status = "cancelled"
        self.flight.save(update_fields=["status"])

        with self.assertRaises(BookingError):
            create_booking(self.alex, self.flight.id)

    def test_departed_flight(self):

        self.flight.departure_time = (
            timezone.now() - timedelta(hours=1)
        )

        self.flight.save(
            update_fields=["departure_time"]
        )

        with self.assertRaises(BookingError):
            create_booking(self.alex, self.flight.id)

    def test_booking_price_is_preserved(self):

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        self.flight.price = Decimal("9000.00")
        self.flight.save(update_fields=["price"])

        booking.refresh_from_db()

        self.assertEqual(
            booking.price,
            Decimal("7500.00")
        )

    def test_cancellation_deadline(self):

        self.flight.cancellation_hours = 24
        self.flight.save()

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        self.assertEqual(
            booking.cancel_until,
            self.flight.departure_time - timedelta(hours=24)
        )

    def test_cancel_after_deadline(self):

        self.flight.cancellation_hours = 24
        self.flight.departure_time = (
            timezone.now() + timedelta(hours=12)
        )
        self.flight.save()

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        with self.assertRaisesMessage(
            BookingError,
            "Срок отмены бронирования истёк"
        ):
            cancel_booking(self.alex, booking.id)

        booking.refresh_from_db()

        self.assertEqual(booking.status, "confirmed")

    def test_cancellation_terms_preserved(self):

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        original_deadline = booking.cancel_until

        self.flight.cancellation_hours = 24
        self.flight.save()

        booking.refresh_from_db()

        self.assertEqual(
            booking.cancel_until,
            original_deadline
        )

        cancel_booking(self.alex, booking.id)

        booking.refresh_from_db()

        self.assertEqual(booking.status, "cancelled")


class ItineraryTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user, cls.other_user, cls.first = create_test_data()
        cls.itinerary = Itinerary.objects.create(user=cls.user)
        cls.second = create_connecting_flight(cls.first)

    def create_segment(self, itinerary, flight, order, status="confirmed"):
        return Booking.objects.create(
            user=self.user,
            flight=flight,
            itinerary=itinerary,
            segment_order=order,
            price=flight.price,
            cancel_until=flight.cancellation_deadline,
            status=status
        )

    def test_direct_bookings_remain_independent(self):
        for flight in (self.first, self.second):
            booking = create_booking(self.other_user, flight.id)
            booking.refresh_from_db()
            self.assertIsNone(booking.itinerary_id)
            self.assertIsNone(booking.segment_order)

        self.assertFalse(self.other_user.itineraries.exists())

    def test_itinerary_stores_ordered_segments(self):
        self.create_segment(self.itinerary, self.second, 2)
        self.create_segment(self.itinerary, self.first, 1)

        itinerary = self.user.itineraries.get()
        self.assertEqual(itinerary, self.itinerary)
        segments = list(itinerary.bookings.order_by("segment_order"))
        self.assertEqual(
            [(b.segment_order, b.flight_id) for b in segments],
            [(1, self.first.id), (2, self.second.id)]
        )
        for booking, flight in zip(segments, (self.first, self.second)):
            self.assertEqual(booking.user_id, itinerary.user_id)
            self.assertEqual(booking.price, flight.price)
            self.assertEqual(booking.cancel_until, flight.cancellation_deadline)

    def test_invalid_segment_fields(self):
        for itinerary, order in (
            (None, 1),
            (self.itinerary, None),
            (self.itinerary, 0),
            (self.itinerary, 3),
        ):
            with self.subTest(itinerary=itinerary, order=order):
                with self.assertRaisesMessage(
                    IntegrityError, "booking_valid_segment"
                ):
                    with transaction.atomic():
                        self.create_segment(itinerary, self.first, order)

    def test_duplicate_segment_order(self):
        self.create_segment(self.itinerary, self.first, 1)
        with self.assertRaisesMessage(IntegrityError, "unique_itinerary_segment"):
            with transaction.atomic():
                self.create_segment(self.itinerary, self.second, 1)

    def test_duplicate_flight_even_after_cancellation(self):
        self.create_segment(self.itinerary, self.first, 1, status="cancelled")
        with self.assertRaisesMessage(IntegrityError, "unique_itinerary_flight"):
            with transaction.atomic():
                self.create_segment(self.itinerary, self.first, 2)

    def test_another_itinerary_can_reuse_flight_and_order(self):
        self.create_segment(self.itinerary, self.first, 1, status="cancelled")
        another = Itinerary.objects.create(user=self.user)
        booking = self.create_segment(another, self.first, 1)
        self.assertEqual(booking.itinerary_id, another.id)

    def test_active_direct_booking_blocks_duplicate_segment(self):
        create_booking(self.user, self.first.id)
        with self.assertRaisesMessage(IntegrityError, "unique_active_booking"):
            with transaction.atomic():
                self.create_segment(self.itinerary, self.first, 1)

    def test_itinerary_protects_owner(self):
        with self.assertRaises(ProtectedError):
            self.user.delete()

    def test_segment_protects_itinerary(self):
        self.create_segment(self.itinerary, self.first, 1)
        with self.assertRaises(ProtectedError):
            self.itinerary.delete()


class ItinerarySegmentValidationTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        _, _, cls.first = create_test_data()
        cls.second = create_connecting_flight(cls.first)

    def set_connection_minutes(self, minutes):
        departure = self.first.arrival_time + timedelta(minutes=minutes)
        self.second.departure_time = departure
        self.second.arrival_time = departure + timedelta(hours=2)
        self.second.save(update_fields=["departure_time", "arrival_time"])

    def assert_rejected(self, first_id, second_id, message):
        with self.assertRaisesMessage(BookingError, message):
            validate_itinerary_segments(first_id, second_id)
        self.assertFalse(Booking.objects.exists())
        self.assertFalse(Itinerary.objects.exists())

    def test_valid_segments_returned_without_booking(self):
        for minutes in (60, 120, 360):
            with self.subTest(minutes=minutes):
                self.set_connection_minutes(minutes)
                segments = validate_itinerary_segments(self.first.id, self.second.id)
                self.assertEqual(segments, (self.first, self.second))
                self.assertFalse(Booking.objects.exists())
                self.assertFalse(Itinerary.objects.exists())

    def test_missing_flight(self):
        missing_id = self.second.id + 1
        self.assert_rejected(missing_id, self.second.id, "Рейс не найден")
        self.assert_rejected(self.first.id, missing_id, "Рейс не найден")

    def test_invalid_flight_ids(self):
        for invalid_id in (None, "invalid", True):
            with self.subTest(invalid_id=invalid_id):
                self.assert_rejected(
                    self.first.id, invalid_id, "Некорректный идентификатор рейса"
                )

    def test_same_flight_twice(self):
        self.assert_rejected(
            self.first.id, self.first.id, "Для пересадки нужны два разных рейса"
        )

    def test_unavailable_status_on_either_segment(self):
        for flight in (self.first, self.second):
            for status in ("cancelled", "completed"):
                with self.subTest(flight=flight, status=status):
                    flight.status = status
                    flight.save(update_fields=["status"])
                    self.assert_rejected(
                        self.first.id,
                        self.second.id,
                        "Рейс недоступен для бронирования"
                    )
            flight.status = "scheduled"
            flight.save(update_fields=["status"])

    def test_departure_at_or_before_now_on_either_segment(self):
        now = timezone.now()
        with patch("booking.services.timezone.now", return_value=now):
            for flight in (self.first, self.second):
                for departure in (now, now - timedelta(seconds=1)):
                    with self.subTest(flight=flight, departure=departure):
                        Flight.objects.filter(pk=flight.pk).update(
                            departure_time=departure
                        )
                        self.assert_rejected(
                            self.first.id, self.second.id, "Рейс уже вылетел"
                        )
                flight.save(update_fields=["departure_time"])

    def test_reversed_segments(self):
        self.assert_rejected(self.second.id, self.first.id, "Некорректная пересадка")

    def test_invalid_route(self):
        for changes in (
            {"departure_airport": "KJA"},
            {"arrival_airport": self.first.departure_airport},
            {"arrival_city": self.first.departure_city.upper()},
        ):
            with self.subTest(changes=changes):
                Flight.objects.filter(pk=self.second.pk).update(**changes)
                self.assert_rejected(
                    self.first.id, self.second.id, "Некорректная пересадка"
                )
                self.second.save(update_fields=list(changes))

    def test_invalid_connection_time(self):
        for minutes in (-1, 59, 361):
            with self.subTest(minutes=minutes):
                self.set_connection_minutes(minutes)
                self.assert_rejected(
                    self.first.id, self.second.id, "Некорректная пересадка"
                )


class CreateItineraryTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user, cls.other_user, cls.first = create_test_data()
        cls.second = create_connecting_flight(cls.first)

    def assert_rejected(self, message):
        before = list(Booking.objects.values())
        with self.assertRaisesMessage(BookingError, message):
            create_itinerary(self.user, self.first.id, self.second.id)
        self.assertFalse(Itinerary.objects.exists())
        self.assertCountEqual(Booking.objects.values(), before)

    def test_purchase_preserves_travel_order_and_segment_terms(self):
        # A later-added flight departs before the existing connection.
        self.first.pk = None
        self.first.flight_number = "DA103"
        self.first.save()
        self.assertGreater(self.first.id, self.second.id)

        itinerary = create_itinerary(self.user, self.first.id, self.second.id)

        self.assertEqual(Itinerary.objects.get(user=self.user), itinerary)
        self.assertEqual(Booking.objects.count(), 2)
        Flight.objects.filter(pk__in=[self.first.pk, self.second.pk]).update(
            price=Decimal("9000.00"), cancellation_hours=0
        )
        segments = list(itinerary.bookings.order_by("segment_order"))
        self.assertEqual(len(segments), 2)
        for order, flight in enumerate((self.first, self.second), start=1):
            booking = segments[order - 1]
            self.assertEqual(booking.segment_order, order)
            self.assertEqual(booking.flight_id, flight.id)
            self.assertEqual(booking.user_id, self.user.id)
            self.assertEqual(booking.status, "confirmed")
            self.assertEqual(booking.price, flight.price)
            self.assertEqual(booking.cancel_until, flight.cancellation_deadline)

    def test_anonymous_user_cannot_purchase(self):
        with self.assertRaisesMessage(BookingError, "Необходимо авторизоваться"):
            create_itinerary(AnonymousUser(), self.first.id, self.second.id)
        self.assertFalse(Itinerary.objects.exists())
        self.assertFalse(Booking.objects.exists())

    def test_rechecks_connection_after_preview(self):
        validate_itinerary_segments(self.first.id, self.second.id)
        Flight.objects.filter(pk=self.second.pk).update(departure_airport="KJA")
        self.assert_rejected("Некорректная пересадка")

    def test_rechecks_flight_status_after_preview(self):
        validate_itinerary_segments(self.first.id, self.second.id)
        Flight.objects.filter(pk=self.first.pk).update(status="cancelled")
        self.assert_rejected("Рейс недоступен для бронирования")

    def test_first_flight_full(self):
        create_booking(self.other_user, self.first.id)
        self.assert_rejected("Нет свободных мест")

    def test_second_flight_fills_after_preview(self):
        validate_itinerary_segments(self.first.id, self.second.id)
        create_booking(self.other_user, self.second.id)
        self.assert_rejected("Нет свободных мест")

    def test_duplicate_on_second_flight_even_with_spare_seats(self):
        Flight.objects.filter(pk=self.second.pk).update(total_seats=2)
        create_booking(self.user, self.second.id)
        self.assert_rejected("У вас уже есть бронирование")

    def test_second_insert_failure_rolls_back_first_booking_and_itinerary(self):
        create = Booking.objects.create

        def create_with_invalid_second_price(**kwargs):
            if kwargs["segment_order"] == 2:
                first = Booking.objects.get(itinerary=kwargs["itinerary"])
                self.assertEqual(first.flight_id, self.first.id)
                kwargs["price"] = Decimal("-1.00")
            return create(**kwargs)

        with patch.object(
            Booking.objects, "create", side_effect=create_with_invalid_second_price
        ):
            with self.assertRaisesMessage(IntegrityError, "booking_price_positive"):
                create_itinerary(self.user, self.first.id, self.second.id)

        self.assertFalse(Booking.objects.exists())
        self.assertFalse(Itinerary.objects.exists())


class ConcurrentBookingTests(TransactionTestCase):

    def setUp(self):
        self.alex, self.maria, self.flight = (
            create_test_data()
        )

    def test_last_seat(self):

        barrier = Barrier(2)

        def book(user_id):

            try:
                user = User.objects.get(id=user_id)

                barrier.wait(timeout=10)

                try:
                    create_booking(user, self.flight.id)
                    return "success"

                except BookingError as error:
                    return str(error)

            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:

            results = list(
                executor.map(
                    book,
                    [self.alex.id, self.maria.id]
                )
            )

        self.assertCountEqual(
            results,
            ["success", "Нет свободных мест"]
        )

        self.assertEqual(
            Booking.objects.filter(
                flight=self.flight,
                status="confirmed"
            ).count(),
            1
        )
