from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Airline, Flight


class FlightTests(TestCase):

    def setUp(self):

        self.airline = Airline.objects.create(
            name="Demo Air",
            country="Россия",
            code="DA"
        )

        departure = timezone.now() + timedelta(days=1)

        self.data = {
            "airline": self.airline,
            "flight_number": "DA101",
            "departure_city": "Москва",
            "departure_airport": "SVO",
            "arrival_city": "Казань",
            "arrival_airport": "KZN",
            "departure_time": departure,
            "arrival_time": departure + timedelta(hours=2),
            "price": Decimal("7500.00"),
            "total_seats": 10,
            "status": "scheduled"
        }

    def test_create_flight(self):
        flight = Flight.objects.create(**self.data)

        self.assertEqual(Flight.objects.count(), 1)
        self.assertEqual(flight.total_seats, 10)

    def test_unique_airline_code(self):

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Airline.objects.create(
                    name="Another Airline",
                    country="Россия",
                    code="DA"
                )

    def test_flight_constraints(self):

        invalid_values = [
            {"price": Decimal("-100.00")},
            {"total_seats": 0},
            {"arrival_airport": "SVO"},
            {"arrival_time": self.data["departure_time"]},
            {"status": "invalid"},
	    {"cancellation_hours": 12},
        ]

        for values in invalid_values:

            with self.subTest(values=values):

                data = {**self.data, **values}

                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        Flight.objects.create(**data)

    def test_duplicate_flight(self):

        Flight.objects.create(**self.data)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Flight.objects.create(**self.data)
