from datetime import time
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from flights.models import Airline, FlightSchedule


class Command(BaseCommand):

    help = "Create demo flight schedules"

    @transaction.atomic
    def handle(self, *args, **options):

        today = timezone.localdate()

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

        def add_schedule(
            airline, number,
            departure_city, departure_airport,
            arrival_city, arrival_airport,
            clock, duration, price, seats,
            weekdays=range(7),
            cancellation_hours=0
        ):

            count = 0

            for weekday in weekdays:

                _, created = FlightSchedule.objects.get_or_create(
                    airline=airline,
                    flight_number=number,
                    weekday=weekday,
                    departure_time=time.fromisoformat(clock),
                    defaults={
                        "departure_city": departure_city,
                        "departure_airport": departure_airport,
                        "arrival_city": arrival_city,
                        "arrival_airport": arrival_airport,
                        "duration_minutes": duration,
                        "price": Decimal(price),
                        "total_seats": seats,
                        "valid_from": today,
                        "cancellation_hours": cancellation_hours,
                        "is_active": True
                    }
                )

                if created:
                    count += 1

            return count

        total = 0

        total += add_schedule(
            demo_air, "DA101",
            "Москва", "SVO", "Казань", "KZN",
            "08:00", 90, "7500.00", 25
        )

        total += add_schedule(
            sky_demo, "DA102",
            "Москва", "VKO", "Казань", "KZN",
            "12:00", 100, "6200.00", 12,
            cancellation_hours=24
        )

        total += add_schedule(
            sky_demo, "SD201",
            "Москва", "SVO", "Санкт-Петербург", "LED",
            "15:00", 90, "8500.00", 20
        )

        total += add_schedule(
            sky_demo, "SD301",
            "Казань", "KZN", "Санкт-Петербург", "LED",
            "11:30", 90, "4000.00", 20,
            cancellation_hours=24
        )

        total += add_schedule(
            demo_air, "DA401",
            "Казань", "KZN", "Москва", "SVO",
            "17:00", 90, "5500.00", 25,
            weekdays=[0, 2, 4]
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Created schedules: {total}"
            )
        )
