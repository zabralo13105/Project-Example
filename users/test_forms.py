from io import StringIO

from django.test import TestCase
from django.urls import reverse
from django.core.management import call_command
from django.contrib.auth import get_user_model

from .forms import RegistrationForm


User = get_user_model()


class UserFormsTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.user = User.objects.create_user(
            username="alex",
            email="alex@example.com",
            password="DemoPassword123"
        )

    def test_valid_registration(self):

        form = RegistrationForm({
            "username": "testuser",
            "email": "test@example.com",
            "password1": "DemoPassword123",
            "password2": "DemoPassword123"
        })

        self.assertTrue(form.is_valid())

    def test_different_passwords(self):

        form = RegistrationForm({
            "username": "testuser",
            "email": "test@example.com",
            "password1": "DemoPassword123",
            "password2": "AnotherPassword123"
        })

        self.assertFalse(form.is_valid())

    def test_login_page(self):

        response = self.client.get(
            reverse("users:login")
        )

        self.assertEqual(response.status_code, 200)

    def test_account_requires_login(self):

        response = self.client.get(
            reverse("users:account")
        )

        self.assertRedirects(
            response,
            "/users/login/?next=/users/account/"
        )

    def test_registration_creates_user(self):

        response = self.client.post(
            reverse("users:register"),
            {
                "username": "newuser",
                "email": "new@example.com",
                "password1": "ExampleRegPass123!",
                "password2": "ExampleRegPass123!"
            }
        )

        self.assertRedirects(
            response,
            reverse("users:login")
        )

        user = User.objects.get(username="newuser")

        self.assertTrue(
            user.check_password("ExampleRegPass123!")
        )

    def test_login(self):

        response = self.client.post(
            reverse("users:login"),
            {
                "username": "alex",
                "password": "DemoPassword123"
            }
        )

        self.assertRedirects(
            response,
            reverse("users:account")
        )

        self.assertIn(
            "_auth_user_id",
            self.client.session
        )

    def test_invalid_login(self):

        response = self.client.post(
            reverse("users:login"),
            {
                "username": "alex",
                "password": "wrong_password"
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            "_auth_user_id",
            self.client.session
        )

    def test_account_page(self):

        call_command(
            "seed_demo",
            stdout=StringIO()
        )

        user = User.objects.get(
            username="demo_alex"
        )

        self.client.force_login(user)

        response = self.client.get(
            reverse("users:account")
        )

        self.assertEqual(response.status_code, 200)

        bookings = response.context["bookings"]

        self.assertEqual(len(bookings), 2)

        for booking in bookings:
            self.assertEqual(
                booking.user_id,
                user.id
            )

    def test_logout(self):

        self.client.force_login(self.user)

        response = self.client.post(
            reverse("users:logout")
        )

        self.assertRedirects(
            response,
            reverse("home")
        )

        self.assertNotIn(
            "_auth_user_id",
            self.client.session
        )
