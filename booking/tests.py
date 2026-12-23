from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from threading import Barrier
from time import monotonic, sleep
from unittest.mock import patch
from django.db import IntegrityError, connection, connections, transaction
from django.db.models.deletion import ProtectedError
from django.test import TransactionTestCase
from datetime import timedelta
from decimal import Decimal

from django.test import Client, TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.urls import reverse
from django.utils import timezone

from flights.models import Airline, Flight
from flights.services import flight_queryset
from .models import Booking, Itinerary
from .services import (
    create_booking,
    create_itinerary,
    cancel_booking,
    cancel_itinerary,
    validate_itinerary_segments,
    BookingError
)


User = get_user_model()


def create_test_data():

    alex = User.objects.create_user(
        username="alex",
        email="alex@example.com"
    )

    maria = User.objects.create_user(
        username="maria",
        email="maria@example.com"
    )

    airline = Airline.objects.create(
        name="Demo Air",
        country="Россия",
        code="DA"
    )

    departure = timezone.now() + timedelta(days=1)

    flight = Flight.objects.create(
        airline=airline,
        flight_number="DA101",
        departure_city="Москва",
        departure_airport="SVO",
        arrival_city="Казань",
        arrival_airport="KZN",
        departure_time=departure,
        arrival_time=departure + timedelta(hours=2),
        price=Decimal("7500.00"),
        total_seats=1,
        status="scheduled"
    )

    return alex, maria, flight


def create_connecting_flight(first):
    departure = first.arrival_time + timedelta(hours=2)
    return Flight.objects.create(
        airline=first.airline,
        flight_number="DA102",
        departure_city=first.arrival_city,
        departure_airport=first.arrival_airport,
        arrival_city="Санкт-Петербург",
        arrival_airport="LED",
        departure_time=departure,
        arrival_time=departure + timedelta(hours=2),
        price=Decimal("4000.00"),
        total_seats=1,
        cancellation_hours=24
    )


class BookingTests(TestCase):

    def setUp(self):
        self.alex, self.maria, self.flight = create_test_data()

    def test_create_booking(self):

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        self.assertEqual(booking.status, "confirmed")
        self.assertEqual(booking.price, self.flight.price)

    def test_duplicate_booking(self):

        create_booking(self.alex, self.flight.id)

        with self.assertRaisesMessage(
            BookingError,
            "У вас уже есть бронирование"
        ):
            create_booking(self.alex, self.flight.id)

    def test_full_flight(self):

        create_booking(self.alex, self.flight.id)

        with self.assertRaisesMessage(
            BookingError,
            "Нет свободных мест"
        ):
            create_booking(self.maria, self.flight.id)

    def test_cancel_booking(self):

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        cancel_booking(self.alex, booking.id)

        booking.refresh_from_db()

        self.assertEqual(booking.status, "cancelled")

        new_booking = create_booking(
            self.maria,
            self.flight.id
        )

        self.assertEqual(
            new_booking.status,
            "confirmed"
        )

    def test_cancel_another_user_booking(self):

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        with self.assertRaises(BookingError):
            cancel_booking(self.maria, booking.id)

    def test_cancelled_flight(self):

        self.flight.status = "cancelled"
        self.flight.save(update_fields=["status"])

        with self.assertRaises(BookingError):
            create_booking(self.alex, self.flight.id)

    def test_departed_flight(self):

        self.flight.departure_time = (
            timezone.now() - timedelta(hours=1)
        )

        self.flight.save(
            update_fields=["departure_time"]
        )

        with self.assertRaises(BookingError):
            create_booking(self.alex, self.flight.id)

    def test_booking_price_is_preserved(self):

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        self.flight.price = Decimal("9000.00")
        self.flight.save(update_fields=["price"])

        booking.refresh_from_db()

        self.assertEqual(
            booking.price,
            Decimal("7500.00")
        )

    def test_cancellation_deadline(self):

        self.flight.cancellation_hours = 24
        self.flight.save()

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        self.assertEqual(
            booking.cancel_until,
            self.flight.departure_time - timedelta(hours=24)
        )

    def test_cancel_after_deadline(self):

        self.flight.cancellation_hours = 24
        self.flight.departure_time = (
            timezone.now() + timedelta(hours=12)
        )
        self.flight.save()

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        with self.assertRaisesMessage(
            BookingError,
            "Срок отмены бронирования истёк"
        ):
            cancel_booking(self.alex, booking.id)

        booking.refresh_from_db()

        self.assertEqual(booking.status, "confirmed")

    def test_cancellation_terms_preserved(self):

        booking = create_booking(
            self.alex,
            self.flight.id
        )

        original_deadline = booking.cancel_until

        self.flight.cancellation_hours = 24
        self.flight.save()

        booking.refresh_from_db()

        self.assertEqual(
            booking.cancel_until,
            original_deadline
        )

        cancel_booking(self.alex, booking.id)

        booking.refresh_from_db()

        self.assertEqual(booking.status, "cancelled")


class ItineraryTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user, cls.other_user, cls.first = create_test_data()
        cls.itinerary = Itinerary.objects.create(user=cls.user)
        cls.second = create_connecting_flight(cls.first)

    def create_segment(self, itinerary, flight, order, status="confirmed"):
        return Booking.objects.create(
            user=self.user,
            flight=flight,
            itinerary=itinerary,
            segment_order=order,
            price=flight.price,
            cancel_until=flight.cancellation_deadline,
            status=status
        )

    def test_direct_bookings_remain_independent(self):
        for flight in (self.first, self.second):
            booking = create_booking(self.other_user, flight.id)
            booking.refresh_from_db()
            self.assertIsNone(booking.itinerary_id)
            self.assertIsNone(booking.segment_order)

        self.assertFalse(self.other_user.itineraries.exists())

    def test_itinerary_stores_ordered_segments(self):
        self.create_segment(self.itinerary, self.second, 2)
        self.create_segment(self.itinerary, self.first, 1)

        itinerary = self.user.itineraries.get()
        self.assertEqual(itinerary, self.itinerary)
        segments = list(itinerary.bookings.order_by("segment_order"))
        self.assertEqual(
            [(b.segment_order, b.flight_id) for b in segments],
            [(1, self.first.id), (2, self.second.id)]
        )
        for booking, flight in zip(segments, (self.first, self.second)):
            self.assertEqual(booking.user_id, itinerary.user_id)
            self.assertEqual(booking.price, flight.price)
            self.assertEqual(booking.cancel_until, flight.cancellation_deadline)

    def test_invalid_segment_fields(self):
        for itinerary, order in (
            (None, 1),
            (self.itinerary, None),
            (self.itinerary, 0),
            (self.itinerary, 3),
        ):
            with self.subTest(itinerary=itinerary, order=order):
                with self.assertRaisesMessage(
                    IntegrityError, "booking_valid_segment"
                ):
                    with transaction.atomic():
                        self.create_segment(itinerary, self.first, order)

    def test_duplicate_segment_order(self):
        self.create_segment(self.itinerary, self.first, 1)
        with self.assertRaisesMessage(IntegrityError, "unique_itinerary_segment"):
            with transaction.atomic():
                self.create_segment(self.itinerary, self.second, 1)

    def test_duplicate_flight_even_after_cancellation(self):
        self.create_segment(self.itinerary, self.first, 1, status="cancelled")
        with self.assertRaisesMessage(IntegrityError, "unique_itinerary_flight"):
            with transaction.atomic():
                self.create_segment(self.itinerary, self.first, 2)

    def test_another_itinerary_can_reuse_flight_and_order(self):
        self.create_segment(self.itinerary, self.first, 1, status="cancelled")
        another = Itinerary.objects.create(user=self.user)
        booking = self.create_segment(another, self.first, 1)
        self.assertEqual(booking.itinerary_id, another.id)

    def test_active_direct_booking_blocks_duplicate_segment(self):
        create_booking(self.user, self.first.id)
        with self.assertRaisesMessage(IntegrityError, "unique_active_booking"):
            with transaction.atomic():
                self.create_segment(self.itinerary, self.first, 1)

    def test_itinerary_protects_owner(self):
        with self.assertRaises(ProtectedError):
            self.user.delete()

    def test_segment_protects_itinerary(self):
        self.create_segment(self.itinerary, self.first, 1)
        with self.assertRaises(ProtectedError):
            self.itinerary.delete()


class ItinerarySegmentValidationTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        _, _, cls.first = create_test_data()
        cls.second = create_connecting_flight(cls.first)

    def set_connection_minutes(self, minutes):
        departure = self.first.arrival_time + timedelta(minutes=minutes)
        self.second.departure_time = departure
        self.second.arrival_time = departure + timedelta(hours=2)
        self.second.save(update_fields=["departure_time", "arrival_time"])

    def assert_rejected(self, first_id, second_id, message):
        with self.assertRaisesMessage(BookingError, message):
            validate_itinerary_segments(first_id, second_id)
        self.assertFalse(Booking.objects.exists())
        self.assertFalse(Itinerary.objects.exists())

    def test_valid_segments_returned_without_booking(self):
        for minutes in (60, 120, 360):
            with self.subTest(minutes=minutes):
                self.set_connection_minutes(minutes)
                segments = validate_itinerary_segments(self.first.id, self.second.id)
                self.assertEqual(segments, (self.first, self.second))
                self.assertFalse(Booking.objects.exists())
                self.assertFalse(Itinerary.objects.exists())

    def test_missing_flight(self):
        missing_id = self.second.id + 1
        self.assert_rejected(missing_id, self.second.id, "Рейс не найден")
        self.assert_rejected(self.first.id, missing_id, "Рейс не найден")

    def test_invalid_flight_ids(self):
        for invalid_id in (None, "invalid", True):
            with self.subTest(invalid_id=invalid_id):
                self.assert_rejected(
                    self.first.id, invalid_id, "Некорректный идентификатор рейса"
                )

    def test_same_flight_twice(self):
        self.assert_rejected(
            self.first.id, self.first.id, "Для пересадки нужны два разных рейса"
        )

    def test_unavailable_status_on_either_segment(self):
        for flight in (self.first, self.second):
            for status in ("cancelled", "completed"):
                with self.subTest(flight=flight, status=status):
                    flight.status = status
                    flight.save(update_fields=["status"])
                    self.assert_rejected(
                        self.first.id,
                        self.second.id,
                        "Рейс недоступен для бронирования"
                    )
            flight.status = "scheduled"
            flight.save(update_fields=["status"])

    def test_departure_at_or_before_now_on_either_segment(self):
        now = timezone.now()
        with patch("booking.services.timezone.now", return_value=now):
            for flight in (self.first, self.second):
                for departure in (now, now - timedelta(seconds=1)):
                    with self.subTest(flight=flight, departure=departure):
                        Flight.objects.filter(pk=flight.pk).update(
                            departure_time=departure
                        )
                        self.assert_rejected(
                            self.first.id, self.second.id, "Рейс уже вылетел"
                        )
                flight.save(update_fields=["departure_time"])

    def test_reversed_segments(self):
        self.assert_rejected(self.second.id, self.first.id, "Некорректная пересадка")

    def test_invalid_route(self):
        for changes in (
            {"departure_airport": "KJA"},
            {"arrival_airport": self.first.departure_airport},
            {"arrival_city": self.first.departure_city.upper()},
        ):
            with self.subTest(changes=changes):
                Flight.objects.filter(pk=self.second.pk).update(**changes)
                self.assert_rejected(
                    self.first.id, self.second.id, "Некорректная пересадка"
                )
                self.second.save(update_fields=list(changes))

    def test_invalid_connection_time(self):
        for minutes in (-1, 59, 361):
            with self.subTest(minutes=minutes):
                self.set_connection_minutes(minutes)
                self.assert_rejected(
                    self.first.id, self.second.id, "Некорректная пересадка"
                )


class CreateItineraryTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user, cls.other_user, cls.first = create_test_data()
        cls.second = create_connecting_flight(cls.first)

    def assert_rejected(self, message):
        before = list(Booking.objects.values())
        with self.assertRaisesMessage(BookingError, message):
            create_itinerary(self.user, self.first.id, self.second.id)
        self.assertFalse(Itinerary.objects.exists())
        self.assertCountEqual(Booking.objects.values(), before)

    def test_purchase_preserves_travel_order_and_segment_terms(self):
        # A later-added flight departs before the existing connection.
        self.first.pk = None
        self.first.flight_number = "DA103"
        self.first.save()
        self.assertGreater(self.first.id, self.second.id)

        itinerary = create_itinerary(self.user, self.first.id, self.second.id)

        self.assertEqual(Itinerary.objects.get(user=self.user), itinerary)
        self.assertEqual(Booking.objects.count(), 2)
        Flight.objects.filter(pk__in=[self.first.pk, self.second.pk]).update(
            price=Decimal("9000.00"), cancellation_hours=0
        )
        segments = list(itinerary.bookings.order_by("segment_order"))
        self.assertEqual(len(segments), 2)
        for order, flight in enumerate((self.first, self.second), start=1):
            booking = segments[order - 1]
            self.assertEqual(booking.segment_order, order)
            self.assertEqual(booking.flight_id, flight.id)
            self.assertEqual(booking.user_id, self.user.id)
            self.assertEqual(booking.status, "confirmed")
            self.assertEqual(booking.price, flight.price)
            self.assertEqual(booking.cancel_until, flight.cancellation_deadline)

    def test_anonymous_user_cannot_purchase(self):
        with self.assertRaisesMessage(BookingError, "Необходимо авторизоваться"):
            create_itinerary(AnonymousUser(), self.first.id, self.second.id)
        self.assertFalse(Itinerary.objects.exists())
        self.assertFalse(Booking.objects.exists())

    def test_rechecks_connection_after_preview(self):
        validate_itinerary_segments(self.first.id, self.second.id)
        Flight.objects.filter(pk=self.second.pk).update(departure_airport="KJA")
        self.assert_rejected("Некорректная пересадка")

    def test_rechecks_flight_status_after_preview(self):
        validate_itinerary_segments(self.first.id, self.second.id)
        Flight.objects.filter(pk=self.first.pk).update(status="cancelled")
        self.assert_rejected("Рейс недоступен для бронирования")

    def test_first_flight_full(self):
        create_booking(self.other_user, self.first.id)
        self.assert_rejected("Нет свободных мест")

    def test_second_flight_fills_after_preview(self):
        validate_itinerary_segments(self.first.id, self.second.id)
        create_booking(self.other_user, self.second.id)
        self.assert_rejected("Нет свободных мест")

    def test_duplicate_on_second_flight_even_with_spare_seats(self):
        Flight.objects.filter(pk=self.second.pk).update(total_seats=2)
        create_booking(self.user, self.second.id)
        self.assert_rejected("У вас уже есть бронирование")

    def test_second_insert_failure_rolls_back_first_booking_and_itinerary(self):
        create = Booking.objects.create

        def create_with_invalid_second_price(**kwargs):
            if kwargs["segment_order"] == 2:
                first = Booking.objects.get(itinerary=kwargs["itinerary"])
                self.assertEqual(first.flight_id, self.first.id)
                kwargs["price"] = Decimal("-1.00")
            return create(**kwargs)

        with patch.object(
            Booking.objects, "create", side_effect=create_with_invalid_second_price
        ):
            with self.assertRaisesMessage(IntegrityError, "booking_price_positive"):
                create_itinerary(self.user, self.first.id, self.second.id)

        self.assertFalse(Booking.objects.exists())
        self.assertFalse(Itinerary.objects.exists())


class CancelItineraryTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user, cls.other_user, cls.first = create_test_data()
        cls.second = create_connecting_flight(cls.first)
        cls.itinerary = create_itinerary(cls.user, cls.first.pk, cls.second.pk)
        cls.first_booking = cls.itinerary.bookings.get(segment_order=1)
        cls.second_booking = cls.itinerary.bookings.get(segment_order=2)

    def assert_segment_state(self, statuses, seats):
        self.assertTrue(Itinerary.objects.filter(pk=self.itinerary.pk).exists())
        self.assertEqual(
            list(self.itinerary.bookings.order_by("segment_order")
                 .values_list("status", flat=True)),
            statuses
        )
        self.assertEqual(
            [flight_queryset().get(pk=flight.pk).seats_available
             for flight in (self.first, self.second)],
            seats
        )

    def test_cancellation_releases_both_seats(self):
        self.assert_segment_state(["confirmed", "confirmed"], [0, 0])

        self.assertEqual(
            cancel_itinerary(self.user, self.itinerary.pk), self.itinerary
        )

        self.assert_segment_state(["cancelled", "cancelled"], [1, 1])

        with self.assertRaisesMessage(BookingError, "Бронирование уже отменено"):
            cancel_itinerary(self.user, self.itinerary.pk)

        self.assert_segment_state(["cancelled", "cancelled"], [1, 1])

    def test_other_user_cannot_cancel_itinerary(self):
        with self.assertRaisesMessage(BookingError, "Маршрут не найден"):
            cancel_itinerary(self.other_user, self.itinerary.pk)

        self.assert_segment_state(["confirmed", "confirmed"], [0, 0])

    def test_cancel_booking_rejects_each_segment(self):
        for booking in (self.first_booking, self.second_booking):
            with self.subTest(segment=booking.segment_order):
                with self.assertRaisesMessage(
                    BookingError, "Маршрут можно отменить только целиком"
                ):
                    cancel_booking(self.user, booking.pk)

        self.assert_segment_state(["confirmed", "confirmed"], [0, 0])

    def test_cannot_cancel_if_one_segment_is_already_cancelled(self):
        Booking.objects.filter(pk=self.second_booking.pk).update(status="cancelled")

        with self.assertRaisesMessage(BookingError, "Бронирование уже отменено"):
            cancel_itinerary(self.user, self.itinerary.pk)

        self.assert_segment_state(["confirmed", "cancelled"], [0, 1])

    def test_cannot_cancel_at_departure_time(self):
        now = timezone.now()
        Flight.objects.filter(pk=self.first.pk).update(departure_time=now)

        with patch("booking.services.timezone.now", return_value=now):
            with self.assertRaisesMessage(
                BookingError, "Нельзя отменить бронь после вылета"
            ):
                cancel_itinerary(self.user, self.itinerary.pk)

        self.assert_segment_state(["confirmed", "confirmed"], [0, 0])

    def test_cannot_cancel_at_second_segments_saved_deadline(self):
        Flight.objects.filter(pk=self.second.pk).update(cancellation_hours=0)

        with patch(
            "booking.services.timezone.now", return_value=self.second_booking.cancel_until
        ):
            with self.assertRaisesMessage(
                BookingError, "Срок отмены бронирования истёк"
            ):
                cancel_itinerary(self.user, self.itinerary.pk)

        self.assert_segment_state(["confirmed", "confirmed"], [0, 0])

    def test_second_update_failure_rolls_back_first_update(self):
        save = Booking.save

        def save_with_invalid_second_status(booking, *args, **kwargs):
            if booking.pk == self.second_booking.pk:
                first = Booking.objects.get(pk=self.first_booking.pk)
                self.assertEqual(first.status, "cancelled")
                booking.status = "invalid"
            return save(booking, *args, **kwargs)

        with patch.object(Booking, "save", new=save_with_invalid_second_status):
            with self.assertRaisesMessage(IntegrityError, "booking_valid_status"):
                cancel_itinerary(self.user, self.itinerary.pk)

        self.assert_segment_state(["confirmed", "confirmed"], [0, 0])


class ItineraryWebTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user, cls.other_user, cls.first = create_test_data()
        cls.user.set_password("TestPassword123")
        cls.user.save(update_fields=["password"])
        cls.second = create_connecting_flight(cls.first)
        cls.preview_url = reverse(
            "booking:itinerary_preview", args=[cls.first.pk, cls.second.pk]
        )
        cls.account_url = reverse("users:account")

    def test_search_to_purchase_and_whole_itinerary_cancellation(self):
        client = Client(enforce_csrf_checks=True)
        search = client.get(reverse("home"), {
            "departure_airport": self.first.departure_airport,
            "arrival_airport": self.second.arrival_airport,
            "departure_date": timezone.localdate(self.first.departure_time).isoformat(),
        })
        self.assertContains(search, f'href="{self.preview_url}"')

        login_url = f'{reverse("users:login")}?next={self.preview_url}'
        self.assertRedirects(
            client.get(self.preview_url), login_url, fetch_redirect_response=False
        )
        login_page = client.get(login_url)
        self.assertContains(login_page, f'name="next" value="{self.preview_url}"')
        login = client.post(login_url, {
            "username": self.user.username,
            "password": "TestPassword123",
            "next": self.preview_url,
            "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
        })
        self.assertRedirects(login, self.preview_url)

        preview = client.get(self.preview_url)
        self.assertContains(preview, self.first.flight_number)
        self.assertContains(preview, self.second.flight_number)
        self.assertContains(preview, "Итого: 11500.00 ₽")
        deadline = timezone.localtime(self.second.cancellation_deadline)
        self.assertContains(preview, deadline.strftime("%d.%m.%Y %H:%M"))
        self.assertFalse(Itinerary.objects.exists())
        self.assertEqual(client.post(self.preview_url).status_code, 403)

        purchase = client.post(self.preview_url, {
            "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
            "price": "1.00",
        })
        self.assertRedirects(purchase, self.account_url)
        itinerary = Itinerary.objects.get(user=self.user)
        segments = list(itinerary.bookings.order_by("segment_order"))
        self.assertEqual(
            [(segment.flight_id, segment.price) for segment in segments],
            [(self.first.pk, self.first.price), (self.second.pk, self.second.price)],
        )

        cancel_url = reverse("booking:cancel_itinerary", args=[itinerary.pk])
        account = client.get(self.account_url)
        self.assertContains(account, "Маршрут с пересадкой", count=1)
        self.assertContains(account, self.first.flight_number)
        self.assertContains(account, self.second.flight_number)
        self.assertContains(account, "Итого за маршрут: 11500.00 ₽")
        self.assertContains(account, f'action="{cancel_url}"', count=1)
        self.assertNotContains(account, "Отменить бронирование")

        self.assertEqual(client.get(cancel_url).status_code, 405)
        self.assertEqual(client.post(cancel_url).status_code, 403)
        self.assertEqual(itinerary.bookings.filter(status="confirmed").count(), 2)

        cancelled = client.post(cancel_url, {
            "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
        }, follow=True)
        self.assertRedirects(cancelled, self.account_url)
        self.assertContains(cancelled, "Маршрут успешно отменён.")
        self.assertNotContains(cancelled, f'action="{cancel_url}"')
        self.assertEqual(itinerary.bookings.filter(status="cancelled").count(), 2)

    def test_purchase_rechecks_availability_after_preview(self):
        self.client.force_login(self.user)
        preview = self.client.get(self.preview_url)
        self.assertContains(preview, "Подтвердить бронирование")
        create_booking(self.other_user, self.second.pk)

        response = self.client.post(self.preview_url, follow=True)
        self.assertContains(response, "Нет свободных мест")
        self.assertNotContains(response, "Подтвердить бронирование")
        self.assertFalse(Itinerary.objects.exists())
        self.assertFalse(Booking.objects.filter(user=self.user).exists())

    def test_other_user_cannot_see_or_cancel_itinerary(self):
        itinerary = create_itinerary(self.user, self.first.pk, self.second.pk)
        cancel_url = reverse("booking:cancel_itinerary", args=[itinerary.pk])
        self.client.force_login(self.other_user)

        response = self.client.post(cancel_url, follow=True)
        self.assertRedirects(response, self.account_url)
        self.assertContains(response, "Маршрут не найден")
        self.assertNotContains(response, self.first.flight_number)
        self.assertNotContains(response, self.second.flight_number)
        self.assertEqual(itinerary.bookings.filter(status="confirmed").count(), 2)


class ConcurrentBookingTests(TransactionTestCase):

    def setUp(self):
        self.alex, self.maria, self.flight = (
            create_test_data()
        )

    def test_last_seat(self):

        barrier = Barrier(2)

        def book(user_id):

            try:
                user = User.objects.get(id=user_id)

                barrier.wait(timeout=10)

                try:
                    create_booking(user, self.flight.id)
                    return "success"

                except BookingError as error:
                    return str(error)

            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:

            results = list(
                executor.map(
                    book,
                    [self.alex.id, self.maria.id]
                )
            )

        self.assertCountEqual(
            results,
            ["success", "Нет свободных мест"]
        )

        self.assertEqual(
            Booking.objects.filter(
                flight=self.flight,
                status="confirmed"
            ).count(),
            1
        )


class ConcurrentItineraryTests(TransactionTestCase):

    def setUp(self):
        self.alex, self.maria, self.first = create_test_data()
        self.shared = create_connecting_flight(self.first)

    def wait_for_lock(self, worker_pid, pending):
        """Check that the worker is waiting for this transaction in PostgreSQL."""
        deadline = monotonic() + 10
        with connection.cursor() as cursor:
            while monotonic() < deadline:
                cursor.execute(
                    "SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))",
                    [worker_pid]
                )
                if cursor.fetchone()[0]:
                    return
                if pending.done():
                    pending.result()
                    self.fail("The second operation did not wait for the first")
                sleep(0.01)
        self.fail("Timed out waiting for the competing operation to block")

    def assert_competing_operation_rejected(
        self, first_operation, second_operation, error
    ):
        worker_pid = Queue()

        def compete():
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_backend_pid()")
                    worker_pid.put(cursor.fetchone()[0])
                second_operation()
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=1) as executor:
            # Keep the first operation uncommitted until the other session waits.
            with transaction.atomic():
                first_operation()
                pending = executor.submit(compete)
                self.wait_for_lock(worker_pid.get(timeout=10), pending)

            with self.assertRaisesMessage(BookingError, error):
                pending.result(timeout=10)

    def assert_last_seat_race(self, first_purchase, second_purchase):
        self.assert_competing_operation_rejected(
            first_purchase, second_purchase, "Нет свободных мест"
        )
        flights = flight_queryset()
        self.assertEqual(flights.get(pk=self.shared.pk).seats_available, 0)
        self.assertFalse(flights.filter(seats_available__lt=0).exists())

    def assert_only_alex_itinerary(self):
        itinerary = Itinerary.objects.get()
        self.assertEqual(itinerary.user_id, self.alex.id)
        self.assertEqual(Booking.objects.count(), 2)
        segments = itinerary.bookings.order_by("segment_order").values_list(
            "user_id", "flight_id", "segment_order", "status"
        )
        self.assertEqual(
            list(segments),
            [
                (self.alex.id, self.first.id, 1, "confirmed"),
                (self.alex.id, self.shared.id, 2, "confirmed"),
            ]
        )

    def test_two_itineraries_compete_for_last_seat(self):
        other_first = Flight.objects.create(
            airline=self.first.airline,
            flight_number="DA103",
            departure_city="Самара",
            departure_airport="KUF",
            arrival_city=self.first.arrival_city,
            arrival_airport=self.first.arrival_airport,
            departure_time=self.first.departure_time,
            arrival_time=self.first.arrival_time,
            price=self.first.price,
            total_seats=1
        )
        self.assert_last_seat_race(
            lambda: create_itinerary(self.alex, self.first.id, self.shared.id),
            lambda: create_itinerary(self.maria, other_first.id, self.shared.id)
        )
        self.assert_only_alex_itinerary()
        self.assertEqual(flight_queryset().get(pk=other_first.pk).seats_available, 1)

    def test_direct_booking_wins_last_seat(self):
        self.assert_last_seat_race(
            lambda: create_booking(self.maria, self.shared.id),
            lambda: create_itinerary(self.alex, self.first.id, self.shared.id)
        )
        self.assertFalse(Itinerary.objects.exists())
        booking = Booking.objects.get()
        self.assertEqual(booking.user_id, self.maria.id)
        self.assertEqual(booking.flight_id, self.shared.id)
        self.assertEqual(booking.status, "confirmed")
        self.assertIsNone(booking.itinerary_id)
        self.assertIsNone(booking.segment_order)
        self.assertEqual(flight_queryset().get(pk=self.first.pk).seats_available, 1)

    def test_itinerary_wins_last_seat_against_direct_booking(self):
        self.assert_last_seat_race(
            lambda: create_itinerary(self.alex, self.first.id, self.shared.id),
            lambda: create_booking(self.maria, self.shared.id)
        )
        self.assert_only_alex_itinerary()

    def test_concurrent_cancellation_releases_both_seats_once(self):
        itinerary = create_itinerary(self.alex, self.first.pk, self.shared.pk)

        def cancel():
            return cancel_itinerary(self.alex, itinerary.pk)

        self.assert_competing_operation_rejected(
            cancel, cancel, "Бронирование уже отменено"
        )

        self.assertEqual(Itinerary.objects.get(), itinerary)
        segments = itinerary.bookings.order_by("segment_order")
        self.assertEqual(
            list(segments.values_list("flight_id", "status")),
            [(self.first.pk, "cancelled"), (self.shared.pk, "cancelled")]
        )
        flights = flight_queryset().order_by("pk")
        self.assertEqual(
            list(flights.values_list("seats_available", flat=True)),
            [1, 1]
        )
