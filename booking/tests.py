from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.db import connections
from django.test import TransactionTestCase
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone

from flights.models import Airline, Flight
from .models import Booking
from .services import (
    create_booking,
    cancel_booking,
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
