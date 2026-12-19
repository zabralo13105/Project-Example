from datetime import date, timedelta
from django.test import SimpleTestCase
from .services import search_flights


class FlightSearchTests(SimpleTestCase):

    def test_search(self):
        tomorrow = date.today() + timedelta(days=1)

        results = search_flights("Москва", "Казань", tomorrow)

        self.assertEqual(len(results), 2)

    def test_no_results(self):
        tomorrow = date.today() + timedelta(days=1)

        results = search_flights("Москва", "Владивосток", tomorrow)

        self.assertEqual(len(results), 0)

    def test_price_sorting(self):
        tomorrow = date.today() + timedelta(days=1)

        results = search_flights("Москва", "Казань", tomorrow)

        self.assertLessEqual(
            results[0]["price"],
            results[1]["price"]
        )
