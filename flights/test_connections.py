from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from booking.services import create_booking

from .models import Airline, Flight
from .connections import search_connecting_flights
from .services import filter_flights


class ConnectingFlightTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.tomorrow = (
            timezone.localdate() + timedelta(days=1)
        )

        departure = timezone.make_aware(
            datetime.combine(cls.tomorrow, time(8, 0))
        )

        airline = Airline.objects.create(
            name="Demo Air",
            country="Россия",
            code="DA"
        )

        second_airline = Airline.objects.create(
            name="Sky Demo",
            country="Россия",
            code="SD"
        )

        cls.first = Flight.objects.create(
            airline=airline,
            flight_number="DA101",
            departure_city="Москва",
            departure_airport="SVO",
            arrival_city="Казань",
            arrival_airport="KZN",
            departure_time=departure,
            arrival_time=departure + timedelta(minutes=90),
            price=Decimal("7500.00"),
            total_seats=5
        )

        cls.second = Flight.objects.create(
            airline=second_airline,
            flight_number="SD301",
            departure_city="Казань",
            departure_airport="KZN",
            arrival_city="Санкт-Петербург",
            arrival_airport="LED",
            departure_time=departure + timedelta(minutes=210),
            arrival_time=departure + timedelta(hours=5),
            price=Decimal("4000.00"),
            total_seats=2
        )

    def search(self):

        return search_connecting_flights(
            "Москва",
            "Санкт-Петербург",
            self.tomorrow
        )

    def test_connecting_search(self):

        results = self.search()

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["price"], Decimal("11500.00"))
        self.assertEqual(results[0]["connection_minutes"], 120)
        self.assertEqual(results[0]["seats_available"], 2)

    def test_different_airports(self):

        self.second.departure_airport = "KJA"
        self.second.save()

        self.assertEqual(len(self.search()), 0)

    def test_short_connection(self):

        self.second.departure_time = (
            self.first.arrival_time + timedelta(minutes=30)
        )
        self.second.save()

        self.assertEqual(len(self.search()), 0)

    def test_long_connection(self):

        self.second.departure_time = (
            self.first.arrival_time + timedelta(hours=7)
        )

        self.second.arrival_time = (
            self.second.departure_time + timedelta(hours=2)
        )

        self.second.save()

        self.assertEqual(len(self.search()), 0)

    def test_cancelled_flight(self):

        self.second.status = "cancelled"
        self.second.save()

        self.assertEqual(len(self.search()), 0)

    def test_full_flight(self):

        self.second.total_seats = 1
        self.second.save()

        user = get_user_model().objects.create_user(
            username="passenger",
            email="passenger@example.com"
        )

        create_booking(user, self.second.id)

        self.assertEqual(len(self.search()), 0)

    def test_overnight_connection(self):

        self.first.departure_time = (
            self.first.departure_time.replace(hour=22)
        )

        self.first.arrival_time = (
            self.first.departure_time + timedelta(minutes=90)
        )

        self.first.save()

        self.second.departure_time = (
            self.first.arrival_time + timedelta(hours=2)
        )

        self.second.arrival_time = (
            self.second.departure_time + timedelta(minutes=90)
        )

        self.second.save()

        results = self.search()

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0]["arrival_date"],
            self.tomorrow + timedelta(days=1)
        )

    def test_connection_boundaries(self):

        for minutes in [60, 360]:

            with self.subTest(minutes=minutes):

                self.second.departure_time = (
                    self.first.arrival_time
                    + timedelta(minutes=minutes)
                )

                self.second.arrival_time = (
                    self.second.departure_time
                    + timedelta(hours=2)
                )

                self.second.save()

                self.assertEqual(len(self.search()), 1)

    def test_connection_filters(self):

        results = self.search()

        self.assertEqual(
            filter_flights(results, max_price=10000),
            []
        )

        self.assertEqual(
            filter_flights(results, airline="Demo Air"),
            []
        )

    def test_home_shows_connection(self):

        response = self.client.get(
            reverse("home"),
            {
                "departure_airport": "Москва",
                "arrival_airport": "Санкт-Петербург",
                "departure_date": self.tomorrow.isoformat()
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(response, "DA101 + SD301")
        self.assertContains(response, "1 пересадка")
