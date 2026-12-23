from datetime import date

from django.core.exceptions import ValidationError
from django.utils import timezone

from .connections import search_connecting_flights
from .services import filter_flights, search_flights


def validate_search(departure, arrival, departure_date, filter_form):
    if not departure or not arrival or not departure_date:
        raise ValidationError("Заполните все поля поиска.")
    if departure.casefold() == arrival.casefold():
        raise ValidationError("Города отправления и назначения должны различаться.")
    if not filter_form.is_valid():
        raise ValidationError("Проверьте параметры фильтрации.")

    try:
        selected_date = date.fromisoformat(departure_date)
    except ValueError as error:
        raise ValidationError("Некорректная дата вылета.") from error

    if selected_date < timezone.localdate():
        raise ValidationError("Дата вылета не может быть в прошлом.")

    return selected_date


def search_routes(departure, arrival, departure_date, filters):
    flights = search_flights(departure, arrival, departure_date)
    flights += search_connecting_flights(departure, arrival, departure_date)
    return filter_flights(flights, **filters)
