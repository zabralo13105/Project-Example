from io import StringIO

from django.test import TestCase
from django.urls import reverse
from django.core.management import call_command
from django.contrib.auth import get_user_model

from booking.models import Booking

from .models import Flight
from .services import get_flight_by_id


User = get_user_model()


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

        cls.user = User.objects.create_user(
            username="passenger",
            email="passenger@example.com"
        )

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

        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "booking:preview",
                args=[self.flight_id]
            )
        )

        self.assertContains(
            response,
            "Подтвердить бронирование"
        )

    def test_booking_requires_login(self):

        url = reverse(
            "booking:preview",
            args=[self.flight_id]
        )

        for method in (self.client.get, self.client.post):

            response = method(url)

            self.assertRedirects(
                response,
                f"/users/login/?next={url}"
            )

    def test_booking_creates_record(self):

        self.client.force_login(self.user)

        before = get_flight_by_id(
            self.flight_id
        )["seats_available"]

        response = self.client.post(
            reverse(
                "booking:preview",
                args=[self.flight_id]
            )
        )

        self.assertRedirects(
            response,
            reverse("users:account")
        )

        booking = Booking.objects.get(
            user=self.user,
            flight_id=self.flight_id
        )

        self.assertEqual(
            booking.status,
            "confirmed"
        )

        after = get_flight_by_id(
            self.flight_id
        )["seats_available"]

        self.assertEqual(after, before - 1)

    def test_duplicate_booking(self):

        self.client.force_login(self.user)

        url = reverse(
            "booking:preview",
            args=[self.flight_id]
        )

        self.client.post(url)

        response = self.client.post(
            url,
            follow=True
        )

        self.assertContains(
            response,
            "У вас уже есть бронирование"
        )

        self.assertEqual(
            Booking.objects.filter(
                user=self.user,
                flight_id=self.flight_id,
                status="confirmed"
            ).count(),
            1
        )

    def test_cancel_booking(self):

        self.client.force_login(self.user)

        before = get_flight_by_id(
            self.flight_id
        )["seats_available"]

        self.client.post(
            reverse(
                "booking:preview",
                args=[self.flight_id]
            )
        )

        booking = Booking.objects.get(
            user=self.user,
            flight_id=self.flight_id
        )

        response = self.client.post(
            reverse(
                "booking:cancel",
                args=[booking.id]
            )
        )

        self.assertRedirects(
            response,
            reverse("users:account")
        )

        booking.refresh_from_db()

        self.assertEqual(
            booking.status,
            "cancelled"
        )

        after = get_flight_by_id(
            self.flight_id
        )["seats_available"]

        self.assertEqual(after, before)

    def test_cancel_another_user_booking(self):

        self.client.force_login(self.user)

        booking = Booking.objects.get(
            user__username="demo_alex",
            flight_id=self.flight_id,
            status="confirmed"
        )

        self.client.post(
            reverse(
                "booking:cancel",
                args=[booking.id]
            )
        )

        booking.refresh_from_db()

        self.assertEqual(
            booking.status,
            "confirmed"
        )

    def test_full_flight(self):

        self.client.force_login(self.user)

        flight = Flight.objects.get(
            flight_number="DA103"
        )

        response = self.client.post(
            reverse(
                "booking:preview",
                args=[flight.id]
            ),
            follow=True
        )

        self.assertContains(
            response,
            "Нет свободных мест"
        )

        self.assertFalse(
            Booking.objects.filter(
                user=self.user,
                flight=flight
            ).exists()
        )

    def test_cancel_get_not_allowed(self):

        self.client.force_login(self.user)

        response = self.client.get(
            reverse("booking:cancel", args=[1])
        )

        self.assertEqual(response.status_code, 405)
