from datetime import date

from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes, renderer_classes
from rest_framework.exceptions import NotFound
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response

from .forms import FlightFilterForm
from .search import search_routes, validate_search
from .services import get_flight_by_id


@api_view(["GET"])
@authentication_classes([])
@renderer_classes([JSONRenderer])
def flight_list(request):
    params = request.query_params
    departure = params.get("departure_airport", "").strip()
    arrival = params.get("arrival_airport", "").strip()
    filter_form = FlightFilterForm(params)

    try:
        selected_date = validate_search(
            departure, arrival, params.get("departure_date", ""), filter_form
        )
        if selected_date == date.max:
            raise ValidationError("Некорректная дата вылета.")
        if "\x00" in departure or "\x00" in arrival:
            raise ValidationError("Некорректный город или код аэропорта.")
    except ValidationError as error:
        return Response({"detail": error.message}, status=status.HTTP_400_BAD_REQUEST)

    routes = search_routes(departure, arrival, selected_date, filter_form.cleaned_data)
    return Response([{"is_connection": False, **route} for route in routes])


@api_view(["GET"])
@authentication_classes([])
@renderer_classes([JSONRenderer])
def flight_detail(request, flight_id):
    if not flight_id.isascii() or not flight_id.isdecimal() or len(flight_id) > 19:
        raise NotFound("Рейс не найден")

    flight = get_flight_by_id(int(flight_id))
    if flight is None:
        raise NotFound("Рейс не найден")

    return Response(flight)
