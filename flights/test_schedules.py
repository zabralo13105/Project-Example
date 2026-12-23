from datetime import time, timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from booking.services import create_booking
from .models import Airline, FlightSchedule, Flight


class FlightScheduleTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.today = timezone.localdate()
        cls.tomorrow = cls.today + timedelta(days=1)

        cls.airline = Airline.objects.create(
            name="Demo Air",
            country="Россия",
            code="DA"
        )

        cls.data = {
            "airline": cls.airline,
            "flight_number": "DA101",
            "departure_city": "Москва",
            "arrival_city": "Казань",
            "departure_airport": "SVO",
            "arrival_airport": "KZN",
            "weekday": cls.tomorrow.weekday(),
            "departure_time": time(8, 0),
            "duration_minutes": 90,
            "price": Decimal("7500.00"),
            "total_seats": 25,
            "valid_from": cls.today
        }

        cls.schedule = FlightSchedule.objects.create(
            **cls.data
        )

    def generate(self, days=15):

        call_command(
            "generate_flights",
            days=days,
            stdout=StringIO()
        )

    def test_weekly_generation(self):

        self.generate()

        flights = Flight.objects.filter(
            schedule=self.schedule
        ).order_by("departure_time")

        dates = [
            timezone.localdate(flight.departure_time)
            for flight in flights
        ]

        self.assertEqual(
            dates,
            [
                self.tomorrow,
                self.tomorrow + timedelta(days=7)
            ]
        )

    def test_disabling_schedule_preserves_existing_flights(self):

        self.generate()
        flights = Flight.objects.filter(schedule=self.schedule).order_by("pk")
        existing = list(flights.values_list("pk", "status"))

        self.schedule.is_active = False
        self.schedule.save(update_fields=["is_active"])

        self.generate(days=16)

        self.assertEqual(list(flights.values_list("pk", "status")), existing)

    def test_schedule_changes_apply_only_to_new_flights(self):
        self.generate()
        flights = Flight.objects.filter(schedule=self.schedule)
        flight = flights.earliest("departure_time")
        user = get_user_model().objects.create_user(username="passenger")
        booking = create_booking(user, flight.pk)
        departure = flight.departure_time
        arrival = flight.arrival_time

        self.schedule.departure_time = time(10, 0)
        self.schedule.duration_minutes = 100
        self.schedule.price = Decimal("9000.00")
        self.schedule.total_seats = 30
        self.schedule.cancellation_hours = 24
        self.schedule.save()

        self.generate(days=16)

        self.assertEqual(flights.count(), 3)
        flight.refresh_from_db()
        self.assertEqual(flight.departure_time, departure)
        self.assertEqual(flight.arrival_time, arrival)
        self.assertEqual(flight.price, self.data["price"])
        self.assertEqual(flight.total_seats, self.data["total_seats"])
        self.assertEqual(flight.cancellation_hours, 0)
        booking.refresh_from_db()
        self.assertEqual(booking.flight_id, flight.pk)
        self.assertEqual(booking.price, self.data["price"])
        self.assertEqual(booking.cancel_until, departure)
        self.assertEqual(booking.status, "confirmed")

        new_flight = flights.latest("departure_time")
        self.assertEqual(
            timezone.localdate(new_flight.departure_time),
            self.tomorrow + timedelta(days=14)
        )
        self.assertEqual(timezone.localtime(new_flight.departure_time).time(), time(10))
        self.assertEqual(
            new_flight.arrival_time - new_flight.departure_time, timedelta(minutes=100)
        )
        self.assertEqual(new_flight.price, self.schedule.price)
        self.assertEqual(new_flight.total_seats, self.schedule.total_seats)
        self.assertEqual(new_flight.cancellation_hours, 24)

    def test_only_scheduled_flights_that_have_arrived_are_completed(self):
        now = timezone.now()
        cases = [
            (now - timedelta(minutes=1), "scheduled", "completed"),
            (now, "scheduled", "completed"),
            (now + timedelta(minutes=1), "scheduled", "scheduled"),
            (now - timedelta(minutes=1), "cancelled", "cancelled"),
        ]
        flights = [
            Flight.objects.create(
                airline=self.airline,
                flight_number=f"DA20{index}",
                departure_city=self.schedule.departure_city,
                departure_airport=self.schedule.departure_airport,
                arrival_city=self.schedule.arrival_city,
                arrival_airport=self.schedule.arrival_airport,
                departure_time=now - timedelta(hours=1),
                arrival_time=arrival,
                price=self.schedule.price,
                total_seats=self.schedule.total_seats,
                status=initial_status,
            )
            for index, (arrival, initial_status, _) in enumerate(cases)
        ]

        with patch(
            "flights.management.commands.generate_flights.timezone.now", return_value=now
        ):
            self.generate(days=1)

        for flight, (_, _, expected_status) in zip(flights, cases):
            with self.subTest(flight=flight.flight_number):
                flight.refresh_from_db()
                self.assertEqual(flight.status, expected_status)

    def test_valid_period(self):

        self.schedule.valid_until = self.tomorrow
        self.schedule.save()

        self.generate()

        self.assertEqual(
            Flight.objects.filter(
                schedule=self.schedule
            ).count(),
            1
        )

    def test_schedule_constraints(self):

        invalid_values = [
            {"weekday": 7},
            {"duration_minutes": 0},
            {"total_seats": 0},
            {"price": Decimal("-100.00")},
            {"arrival_airport": "SVO"},
            {"departure_airport": "123"},
            {"departure_city": " "},
            {
                "valid_until":
                self.today - timedelta(days=1)
            },
	    {"cancellation_hours": 12},
        ]

        for values in invalid_values:

            with self.subTest(values=values):

                with self.assertRaises(IntegrityError):
                    with transaction.atomic():

                        FlightSchedule.objects.filter(
                            id=self.schedule.id
                        ).update(**values)

    def test_duplicate_schedule(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():

                FlightSchedule.objects.create(
                    **self.data
                )

    def test_repeat_generation_preserves_existing_flights(self):
        self.generate()

        flights = Flight.objects.filter(schedule=self.schedule).order_by("departure_time")
        expected = list(flights.values_list("pk", "status"))
        self.assertEqual(len(expected), 2)

        self.generate()

        self.assertEqual(list(flights.values_list("pk", "status")), expected)
        flight = flights.first()
        flight.status = "cancelled"
        flight.save(update_fields=["status"])
        expected[0] = (flight.pk, "cancelled")

        self.generate()

        self.assertEqual(list(flights.values_list("pk", "status")), expected)
