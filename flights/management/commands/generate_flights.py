from datetime import datetime, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from flights.models import FlightSchedule, Flight


class Command(BaseCommand):

    help = "Generate flights from schedules"

    def add_arguments(self, parser):

        parser.add_argument(
            "--days",
            type=int,
            default=30
        )

    @transaction.atomic
    def handle(self, *args, **options):

        days = options["days"]

        if not 1 <= days <= 365:
            raise CommandError(
                "days must be between 1 and 365"
            )

        now = timezone.now()
        today = timezone.localdate(now)
        last_day = today + timedelta(days=days - 1)

        completed_count = Flight.objects.filter(
            status="scheduled",
            arrival_time__lte=now
        ).update(
            status="completed"
        )

        # Serialize generation for each schedule, including its date check.
        schedules = FlightSchedule.objects.select_for_update().filter(
            is_active=True
        ).order_by("pk")

        created_count = 0

        for schedule in schedules:

            existing_dates = set(
                schedule.flights.filter(
                    departure_time__date__range=(today, last_day)
                ).dates("departure_time", "day")
            )

            for offset in range(days):

                day = today + timedelta(days=offset)

                if day in existing_dates:
                    continue

                if day.weekday() != schedule.weekday:
                    continue

                if day < schedule.valid_from:
                    continue

                if (
                    schedule.valid_until is not None
                    and day > schedule.valid_until
                ):
                    continue

                departure = timezone.make_aware(
                    datetime.combine(
                        day,
                        schedule.departure_time
                    )
                )

                if departure <= now:
                    continue

                arrival = departure + timedelta(
                    minutes=schedule.duration_minutes
                )

                _, created = Flight.objects.get_or_create(
                    airline_id=schedule.airline_id,
                    flight_number=schedule.flight_number,
                    departure_time=departure,
                    defaults={
                        "schedule": schedule,
                        "departure_city": schedule.departure_city,
                        "departure_airport": schedule.departure_airport,
                        "arrival_city": schedule.arrival_city,
                        "arrival_airport": schedule.arrival_airport,
                        "arrival_time": arrival,
                        "price": schedule.price,
                        "total_seats": schedule.total_seats,
                        "cancellation_hours": schedule.cancellation_hours,
                        "status": "scheduled"
                    }
                )

                if created:
                    created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Created flights: {created_count}"
            )
        )

        self.stdout.write(
            f"Completed flights: {completed_count}"
        )

