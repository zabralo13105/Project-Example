from django.test import SimpleTestCase
from django.urls import reverse

from .forms import RegistrationForm


class UserFormsTests(SimpleTestCase):

    def test_valid_registration(self):
        form = RegistrationForm({
            "username": "testuser",
            "email": "test@example.com",
            "password1": "DemoPassword123",
            "password2": "DemoPassword123",
        })

        self.assertTrue(form.is_valid())

    def test_different_passwords(self):
        form = RegistrationForm({
            "username": "testuser",
            "email": "test@example.com",
            "password1": "DemoPassword123",
            "password2": "AnotherPassword123",
        })

        self.assertFalse(form.is_valid())

    def test_login_page(self):
        response = self.client.get(reverse("users:login"))

        self.assertEqual(response.status_code, 200)

    def test_account_page(self):
        response = self.client.get(reverse("users:account"))

        self.assertEqual(response.status_code, 200)
