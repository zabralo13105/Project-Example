from datetime import time, timedelta
from decimal import Decimal
from io import StringIO

from django.test import TestCase
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.utils import timezone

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

    def generate(self):

        call_command(
            "generate_flights",
            days=15,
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

    def test_repeat_generation(self):

        self.generate()
        self.generate()

        self.assertEqual(
            Flight.objects.filter(
                schedule=self.schedule
            ).count(),
            2
        )

    def test_inactive_schedule(self):

        self.schedule.is_active = False
        self.schedule.save()

        self.generate()

        self.assertFalse(
            Flight.objects.filter(
                schedule=self.schedule
            ).exists()
        )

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

    def test_existing_flight_preserved(self):

        self.generate()

        flight = Flight.objects.filter(
            schedule=self.schedule
        ).earliest("departure_time")

        flight.status = "cancelled"
        flight.save(update_fields=["status"])

        self.generate()

        flight.refresh_from_db()

        self.assertEqual(
            flight.status,
            "cancelled"
        )
