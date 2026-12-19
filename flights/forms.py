from django import forms
from .services import get_airlines


class FlightFilterForm(forms.Form):

    max_price = forms.IntegerField(
        label="Цена до, ₽",
        required=False,
        min_value=0
    )

    airline = forms.ChoiceField(
        label="Авиакомпания",
        required=False
    )

    departure_period = forms.ChoiceField(
        label="Время вылета",
        required=False,
        choices=[
            ("", "Любое время"),
            ("morning", "Утро"),
            ("day", "День"),
            ("evening", "Вечер"),
            ("night", "Ночь"),
        ]
    )

    sort_by = forms.ChoiceField(
        label="Сортировка",
        required=False,
        initial="price_asc",
        choices=[
            ("price_asc", "Сначала дешёвые"),
            ("price_desc", "Сначала дорогие"),
            ("departure_time", "По времени вылета"),
        ]
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["airline"].choices = [
            ("", "Все авиакомпании")
        ] + [
            (airline, airline)
            for airline in get_airlines()
        ]
