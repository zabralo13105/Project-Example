from datetime import datetime, time, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Airline, Flight


class FlightAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.tomorrow = timezone.localdate() + timedelta(days=1)
        departure = timezone.make_aware(datetime.combine(cls.tomorrow, time(8)))
        airline = Airline.objects.create(name="Demo Air", country="Россия", code="DA")
        origin = ("Москва", "SVO")
        transfer = ("Казань", "KZN")
        destination = ("Санкт-Петербург", "LED")
        leg_data = (
            ("DA101", origin, destination, 0, 8000),
            ("DA102", origin, transfer, 0, 4500),
            ("DA103", transfer, destination, 3, 5500),
        )
        cls.direct, cls.first, cls.second = [
            Flight.objects.create(
                airline=airline,
                flight_number=number,
                departure_city=start[0],
                departure_airport=start[1],
                arrival_city=end[0],
                arrival_airport=end[1],
                departure_time=departure + timedelta(hours=offset),
                arrival_time=departure + timedelta(hours=offset + 1),
                price=price,
                total_seats=5,
            )
            for number, start, end, offset, price in leg_data
        ]
        cls.search_params = {
            "departure_airport": "SVO",
            "arrival_airport": "LED",
            "departure_date": cls.tomorrow.isoformat(),
        }

    def test_search_returns_direct_flight_and_connection(self):
        response = self.client.get(reverse("api_flight_list"), self.search_params)

        self.assertEqual(response.status_code, 200)
        direct, connection = response.json()
        self.assertIs(direct["is_connection"], False)
        self.assertEqual(direct["id"], self.direct.pk)
        self.assertIs(connection["is_connection"], True)
        self.assertEqual(connection["first"]["id"], self.first.pk)
        self.assertEqual(connection["second"]["id"], self.second.pk)
        self.assertEqual(connection["connection_minutes"], 120)

    def test_search_returns_empty_list_when_filter_excludes_results(self):
        params = {**self.search_params, "max_price": 0}
        response = self.client.get(reverse("api_flight_list"), params)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_search_rejects_invalid_parameters(self):
        cases = (
            ("departure_airport", " "),
            ("departure_airport", "SVO\x00"),
            ("arrival_airport", "svo"),
            ("departure_date", "invalid"),
            ("departure_date", (self.tomorrow - timedelta(days=2)).isoformat()),
            ("departure_date", "9999-12-31"),
            ("max_price", -1),
        )
        for field, value in cases:
            with self.subTest(field=field, value=value):
                params = {**self.search_params, field: value}
                response = self.client.get(reverse("api_flight_list"), params)

                self.assertEqual(response.status_code, 400)
                self.assertTrue(response.json()["detail"])

    def test_detail_returns_flight(self):
        response = self.client.get(reverse("api_flight_detail", args=[self.direct.pk]))

        self.assertEqual(response.status_code, 200)
        flight = response.json()
        self.assertEqual(flight["id"], self.direct.pk)
        self.assertEqual(flight["flight_number"], self.direct.flight_number)
        self.assertEqual(flight["departure_date"], self.tomorrow.isoformat())
        self.assertEqual(flight["price"], 8000)
        self.assertEqual(flight["seats_available"], 5)

    def test_detail_returns_json_not_found(self):
        for flight_id in (0, "invalid", 10**19 - 1):
            with self.subTest(flight_id=flight_id):
                response = self.client.get(reverse("api_flight_detail", args=[flight_id]))

                self.assertEqual(response.status_code, 404)
                self.assertTrue(response.json()["detail"])

    def test_endpoints_reject_post(self):
        urls = (
            reverse("api_flight_list"),
            reverse("api_flight_detail", args=[self.direct.pk]),
        )
        for url in urls:
            with self.subTest(url=url):
                response = self.client.post(url)

                self.assertEqual(response.status_code, 405)
                self.assertTrue(response.json()["detail"])
