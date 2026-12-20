from django.db import models


class Airline(models.Model):
    name = models.CharField(max_length=100)
    country = models.CharField(max_length=100)
    code = models.CharField(max_length=3, unique=True)

    class Meta:
        db_table = "airlines"

    def __str__(self):
        return self.name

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
        ]

    def __str__(self):
        return self.flight_number
