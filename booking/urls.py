from django.urls import path
from . import views

app_name = "booking"

urlpatterns = [
    path(
        "itinerary/<int:first_id>/<int:second_id>/",
        views.itinerary_preview,
        name="itinerary_preview"
    ),
    path(
        "itinerary/<int:itinerary_id>/cancel/",
        views.cancel_itinerary_view,
        name="cancel_itinerary"
    ),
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
