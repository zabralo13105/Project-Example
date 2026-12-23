from copy import deepcopy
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

    def test_filters_return_matching_flight(self):
        cases = (
            ({"max_price": 7000}, "price", 6200),
            ({"airline": "Demo Air"}, "airline", "Demo Air"),
            ({"departure_period": "morning"}, "departure_time", "08:00"),
        )
        for filters, field, expected in cases:
            with self.subTest(**filters):
                results = filter_flights(deepcopy(self.flights), **filters)
                self.assertEqual(len(results), 1)
                self.assertEqual(results[0][field], expected)

    def test_sorting_returns_expected_first_flight(self):
        cases = (
            ("price_desc", "price", 7500),
            ("departure_time", "departure_time", "08:00"),
        )
        for sort_by, field, expected in cases:
            with self.subTest(sort_by=sort_by):
                results = filter_flights(deepcopy(self.flights), sort_by=sort_by)
                self.assertEqual(results[0][field], expected)

    def test_invalid_price(self):
        form = FlightFilterForm({
            "max_price": -100
        })

        self.assertFalse(form.is_valid())
