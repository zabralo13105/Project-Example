from datetime import timedelta
from io import StringIO

from django.test import TestCase
from django.core.management import call_command
from django.utils import timezone

from .services import search_flights, filter_flights
from .forms import FlightFilterForm


class FlightFilterTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        call_command(
            "seed_demo",
            stdout=StringIO()
        )

    def setUp(self):
        tomorrow = timezone.localdate() + timedelta(days=1)

        self.flights = search_flights(
            "Москва",
            "Казань",
            tomorrow
        )

    def test_max_price(self):
        results = filter_flights(
            self.flights,
            max_price=7000
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["price"], 6200)

    def test_airline(self):
        results = filter_flights(
            self.flights,
            airline="Demo Air"
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["airline"], "Demo Air")

    def test_morning(self):
        results = filter_flights(
            self.flights,
            departure_period="morning"
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["departure_time"], "08:00")

    def test_price_descending(self):
        results = filter_flights(
            self.flights,
            sort_by="price_desc"
        )

        self.assertEqual(results[0]["price"], 7500)

    def test_sort_by_time(self):
        results = filter_flights(
            self.flights,
            sort_by="departure_time"
        )

        self.assertEqual(results[0]["departure_time"], "08:00")

    def test_invalid_price(self):
        form = FlightFilterForm({
            "max_price": -100
        })

        self.assertFalse(form.is_valid())
