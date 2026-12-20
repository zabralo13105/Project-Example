from django.urls import path
from . import views

app_name = "booking"

urlpatterns = [
    path(
        "cancel/<int:booking_id>/",
        views.cancel_booking_view,
        name="cancel"
    ),

    path(
        "<int:flight_id>/",
        views.booking_preview,
        name="preview"
    ),
]
