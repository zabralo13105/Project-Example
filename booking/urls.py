from django.urls import path
from . import views

app_name = "booking"

urlpatterns = [
    path(
        "<int:flight_id>/",
        views.booking_preview,
        name="preview"
    ),
]
