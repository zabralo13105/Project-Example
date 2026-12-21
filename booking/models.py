from django.db import models
from django.conf import settings
from flights.models import Flight


class Booking(models.Model):

    STATUS_CHOICES = [
        ("confirmed", "Подтверждено"),
        ("cancelled", "Отменено"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bookings"
    )

    flight = models.ForeignKey(
        Flight,
        on_delete=models.PROTECT,
        related_name="bookings"
    )

    booking_date = models.DateTimeField(
        auto_now_add=True
    )

    cancel_until = models.DateTimeField()

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="confirmed"
    )

    class Meta:
        db_table = "bookings"

        constraints = [
            models.UniqueConstraint(
                fields=["user", "flight"],
                condition=models.Q(status="confirmed"),
                name="unique_active_booking"
            ),

            models.CheckConstraint(
                condition=models.Q(price__gte=0),
                name="booking_price_positive"
            ),
	    models.CheckConstraint(
 	         condition=models.Q(
	            status__in=["confirmed", "cancelled"]
                 ),
                 name="booking_valid_status"
            ),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.flight.flight_number}"
