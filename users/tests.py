from django.test import TestCase
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction


User = get_user_model()


class UserTests(TestCase):

    def test_create_user(self):
        user = User.objects.create_user(
            username="alex",
            email="alex@example.com",
            password="TestPassword123"
        )

        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(user.username, "alex")
        self.assertTrue(
            user.check_password("TestPassword123")
        )

    def test_unique_email(self):
        User.objects.create_user(
            username="alex",
            email="alex@example.com"
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    username="maria",
                    email="alex@example.com"
                )
