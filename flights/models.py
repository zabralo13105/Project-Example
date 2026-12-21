from django.db import models
from datetime import timedelta
from django.db import models


CANCELLATION_CHOICES = [
    (0, "Гибкий"),
    (24, "Стандартный"),
]

class Airline(models.Model):
    name = models.CharField(max_length=100)
    country = models.CharField(max_length=100)
    code = models.CharField(max_length=3, unique=True)

    class Meta:
        db_table = "airlines"

    def __str__(self):
        return self.name

class FlightSchedule(models.Model):

    WEEKDAYS = [
        (0, "Понедельник"),
        (1, "Вторник"),
        (2, "Среда"),
        (3, "Четверг"),
        (4, "Пятница"),
        (5, "Суббота"),
        (6, "Воскресенье"),
    ]

    airline = models.ForeignKey(
        Airline,
        on_delete=models.PROTECT,
        related_name="schedules"
    )

    flight_number = models.CharField(max_length=10)

    departure_city = models.CharField(max_length=100)
    arrival_city = models.CharField(max_length=100)

    departure_airport = models.CharField(max_length=3)
    arrival_airport = models.CharField(max_length=3)

    weekday = models.PositiveSmallIntegerField(
        choices=WEEKDAYS
    )

    departure_time = models.TimeField()

    duration_minutes = models.PositiveIntegerField()

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    total_seats = models.PositiveIntegerField()

    cancellation_hours = models.PositiveSmallIntegerField(
        choices=CANCELLATION_CHOICES,
        default=0
    )

    valid_from = models.DateField()

    valid_until = models.DateField(
        null=True,
        blank=True
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "flight_schedules"

        constraints = [

            models.CheckConstraint(
                condition=models.Q(
                    weekday__gte=0,
                    weekday__lte=6
                ),
                name="schedule_valid_weekday"
            ),

            models.CheckConstraint(
                condition=models.Q(duration_minutes__gt=0),
                name="schedule_valid_duration"
            ),

            models.CheckConstraint(
                condition=models.Q(price__gte=0),
                name="schedule_valid_price"
            ),

            models.CheckConstraint(
                condition=models.Q(total_seats__gt=0),
                name="schedule_valid_seats"
            ),

            models.CheckConstraint(
                condition=~models.Q(
                    departure_airport=models.F("arrival_airport")
                ),
                name="schedule_different_airports"
            ),

            models.CheckConstraint(
                condition=models.Q(
                    departure_airport__regex=r"^[A-Z]{3}$",
                    arrival_airport__regex=r"^[A-Z]{3}$"
                ),
                name="schedule_valid_airport_codes"
            ),

            models.CheckConstraint(
                condition=models.Q(
                    flight_number__regex=r"\S",
                    departure_city__regex=r"\S",
                    arrival_city__regex=r"\S"
                ),
                name="schedule_required_text"
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(valid_until__isnull=True)
                    |
                    models.Q(
                        valid_until__gte=models.F("valid_from")
                    )
                ),
                name="schedule_valid_period"
            ),

            models.UniqueConstraint(
                fields=[
                    "airline",
                    "flight_number",
                    "weekday",
                    "departure_time"
                ],
                name="unique_weekly_schedule"
            ),

	    models.CheckConstraint(
    		condition=models.Q(cancellation_hours__in=[0, 24]),
    		name="schedule_valid_cancellation_hours"
	    ),

        ]

    def __str__(self):
        return f"{self.flight_number} - {self.get_weekday_display()}"

class Flight(models.Model):

    STATUS_CHOICES = [
        ("scheduled", "Запланирован"),
        ("cancelled", "Отменён"),
        ("completed", "Завершён"),
    ]

    flight_number = models.CharField(max_length=10)

    airline = models.ForeignKey(
        Airline,
        on_delete=models.PROTECT,
        related_name="flights"
    )

    schedule = models.ForeignKey(
        FlightSchedule,
        on_delete=models.PROTECT,
        related_name="flights",
        null=True,
        blank=True
    )

    departure_city = models.CharField(max_length=100)
    arrival_city = models.CharField(max_length=100)

    departure_airport = models.CharField(max_length=3)
    arrival_airport = models.CharField(max_length=3)

    departure_time = models.DateTimeField()
    arrival_time = models.DateTimeField()

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    total_seats = models.PositiveIntegerField()

    cancellation_hours = models.PositiveSmallIntegerField(
        choices=CANCELLATION_CHOICES,
        default=0
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="scheduled"
    )

    class Meta:
        db_table = "flights"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gte=0),
                name="flight_price_positive"
            ),

            models.CheckConstraint(
                condition=models.Q(total_seats__gt=0),
                name="flight_seats_positive"
            ),

            models.CheckConstraint(
                condition=models.Q(
                    arrival_time__gt=models.F("departure_time")
                ),
                name="flight_valid_time"
            ),

            models.CheckConstraint(
                condition=~models.Q(
                    departure_airport=models.F("arrival_airport")
                ),
                name="flight_different_airports"
            ),

            models.UniqueConstraint(
                fields=["airline", "flight_number", "departure_time"],
                name="unique_flight_departure"
            ),
            models.CheckConstraint(
	        condition=models.Q(
	            status__in=["scheduled", "cancelled", "completed"]
	        ),
	        name="flight_valid_status"
	    ),
	    models.CheckConstraint(
	        condition=models.Q(
	            departure_airport__regex=r"^[A-Z]{3}$",
	            arrival_airport__regex=r"^[A-Z]{3}$"
	        ),
	        name="flight_valid_airport_codes"
	    ),

	    models.CheckConstraint(
	        condition=models.Q(
	            flight_number__regex=r"\S",
	            departure_city__regex=r"\S",
	            arrival_city__regex=r"\S"
	        ),
	        name="flight_required_text"
	    ),

	    models.CheckConstraint(
		condition=models.Q(cancellation_hours__in=[0, 24]),
		name="flight_valid_cancellation_hours"
	    ),
        ]

    @property
    def cancellation_deadline(self):
        return self.departure_time - timedelta(
            hours=self.cancellation_hours
        )

    def __str__(self):
        return self.flight_number
