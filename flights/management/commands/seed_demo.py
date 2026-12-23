from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from flights.models import Airline, Flight
from booking.models import Booking


class Command(BaseCommand):
    help = "Populate the database with demo data"

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        today = timezone.localdate()

        # Пользователи

        def create_demo_user(username):
            user = User.objects.filter(
                username=username
            ).first()

            if user is None:
                user = User.objects.create_user(
                    username=username,
                    email=f"{username}@example.com",
                    password=None
                )

            return user

        alex = create_demo_user("demo_alex")
        maria = create_demo_user("demo_maria")

        # Авиакомпании

        demo_air, _ = Airline.objects.get_or_create(
            code="DA",
            defaults={
                "name": "Demo Air",
                "country": "Россия"
            }
        )

        sky_demo, _ = Airline.objects.get_or_create(
            code="SD",
            defaults={
                "name": "Sky Demo",
                "country": "Россия"
            }
        )

        # Преобразование даты и времени

        def make_datetime(days, clock):
            day = today + timedelta(days=days)

            result = datetime.combine(
                day,
                time.fromisoformat(clock)
            )

            return timezone.make_aware(result)

        # Создание рейса

        def add_flight(
            airline, number, arrival_city, arrival_airport,
            days, departure, arrival, price, seats,
            status="scheduled",
            departure_airport="SVO",
            bookings=()
        ):
            flight, created = Flight.objects.get_or_create(
                airline=airline,
                flight_number=number,
                departure_time=make_datetime(days, departure),
                defaults={
                    "departure_city": "Москва",
                    "departure_airport": departure_airport,
                    "arrival_city": arrival_city,
                    "arrival_airport": arrival_airport,
                    "arrival_time": make_datetime(days, arrival),
                    "price": Decimal(price),
                    "total_seats": seats,
                    "status": status
                }
            )

            if created:
                for user, booking_status in bookings:
                    Booking.objects.create(
                        user=user,
                        flight=flight,
                        price=flight.price,
			cancel_until=flight.cancellation_deadline,
                        status=booking_status
                    )

                self.stdout.write(f"{number}: created")
            else:
                self.stdout.write(f"{number}: already exists")

        # Рейсы и бронирования

        add_flight(
            demo_air, "DA101", "Казань", "KZN",
            1, "08:00", "09:30", "7500.00", 25,
            bookings=[
                (alex, "confirmed"),
                (maria, "cancelled")
            ]
        )

        add_flight(
            sky_demo, "DA102", "Казань", "KZN",
            1, "12:00", "13:40", "6200.00", 12,
            departure_airport="VKO"
        )

        add_flight(
            sky_demo, "SD201", "Санкт-Петербург", "LED",
            1, "15:00", "16:30", "8500.00", 2,
            bookings=[
                (maria, "confirmed")
            ]
        )

        add_flight(
            demo_air, "DA103", "Казань", "KZN",
            2, "19:00", "20:30", "6000.00", 1,
            bookings=[
                (alex, "confirmed")
            ]
        )

        add_flight(
            demo_air, "DA104", "Казань", "KZN",
            1, "21:00", "22:30", "5000.00", 10,
            status="cancelled"
        )

        add_flight(
            sky_demo, "SD202", "Санкт-Петербург", "LED",
            -1, "11:00", "12:30", "7000.00", 20,
            status="completed"
        )

        self.stdout.write(
            self.style.SUCCESS("Demo data loaded successfully")
        )
