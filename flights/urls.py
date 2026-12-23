from django.urls import path
from . import api, views

urlpatterns = [
    path("", views.home, name="home"),
    path(
        "flights/<int:flight_id>/",
        views.flight_detail,
        name="flight_detail"
    ),
    path("api/flights/", api.flight_list, name="api_flight_list"),
    path("api/flights/<str:flight_id>/", api.flight_detail, name="api_flight_detail"),
]
