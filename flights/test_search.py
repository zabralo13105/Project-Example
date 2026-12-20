from datetime import timedelta
from io import StringIO

from django.test import TestCase
from django.core.management import call_command
from django.utils import timezone

from .services import search_flights


class FlightSearchTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        call_command(
            "seed_demo",
            stdout=StringIO()
        )

    def test_search(self):

        tomorrow = timezone.localdate() + timedelta(days=1)

        results = search_flights(
            "Москва", "Казань", tomorrow
        )

        self.assertEqual(len(results), 2)

    def test_no_results(self):

        tomorrow = timezone.localdate() + timedelta(days=1)

        results = search_flights(
            "Москва", "Владивосток", tomorrow
        )

        self.assertEqual(len(results), 0)

    def test_price_sorting(self):

        tomorrow = timezone.localdate() + timedelta(days=1)

        results = search_flights(
            "Москва", "Казань", tomorrow
        )

        self.assertLessEqual(
            results[0]["price"],
            results[1]["price"]
        )

    def test_search_by_airport_code(self):

        tomorrow = timezone.localdate() + timedelta(days=1)

        results = search_flights(
            "SVO", "KZN", tomorrow
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0]["flight_number"],
            "DA101"
        )

    def test_full_flight_excluded(self):

        day = timezone.localdate() + timedelta(days=2)

        results = search_flights(
            "Москва", "Казань", day
        )

        self.assertEqual(len(results), 0)
