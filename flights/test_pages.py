from io import StringIO

from django.test import TestCase
from django.urls import reverse
from django.core.management import call_command

from .models import Flight


class FlightPagesTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        call_command(
            "seed_demo",
            stdout=StringIO()
        )

        cls.flight_id = Flight.objects.get(
            flight_number="DA101"
        ).id

    def test_flight_detail(self):

        response = self.client.get(
            reverse(
                "flight_detail",
                args=[self.flight_id]
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "DA101")

    def test_flight_not_found(self):

        response = self.client.get(
            reverse("flight_detail", args=[999999])
        )

        self.assertEqual(response.status_code, 404)

    def test_booking_page(self):

        response = self.client.get(
            reverse(
                "booking:preview",
                args=[self.flight_id]
            )
        )

        self.assertEqual(response.status_code, 200)

    def test_booking_preview(self):

        response = self.client.post(
            reverse(
                "booking:preview",
                args=[self.flight_id]
            )
        )

        self.assertContains(
            response,
            "Проверка пройдена"
        )
