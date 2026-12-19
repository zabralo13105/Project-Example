from .sample_data import get_sample_flights

def get_flight_by_id(flight_id):
    flights = get_sample_flights()

    for flight in flights:
        if flight["id"] == flight_id:
            return flight

    return None

def search_flights(departure, arrival, departure_date):
    flights = get_sample_flights()
    results = []

    for flight in flights:
        if (
            departure.casefold()
            in flight["departure_airport"].casefold()
            and arrival.casefold()
            in flight["arrival_airport"].casefold()
            and flight["departure_date"] == departure_date
            and flight["seats_available"] > 0
        ):
            results.append(flight)

    results.sort(key=lambda flight: flight["price"])

    return results

def get_airlines():
    flights = get_sample_flights()

    return sorted({
        flight["airline"] for flight in flights
    })


def filter_flights(
    flights,
    max_price=None,
    airline="",
    departure_period="",
    sort_by="price_asc"
):
    results = []

    for flight in flights:

        if max_price is not None:
            if flight["price"] > max_price:
                continue

        if airline and flight["airline"] != airline:
            continue

        hour = int(flight["departure_time"][:2])

        if departure_period == "morning":
            if not 6 <= hour < 12:
                continue

        elif departure_period == "day":
            if not 12 <= hour < 18:
                continue

        elif departure_period == "evening":
            if not 18 <= hour < 24:
                continue

        elif departure_period == "night":
            if not 0 <= hour < 6:
                continue

        results.append(flight)

    if sort_by == "price_desc":
        results.sort(
            key=lambda flight: flight["price"],
            reverse=True
        )

    elif sort_by == "departure_time":
        results.sort(
            key=lambda flight: flight["departure_time"]
        )

    else:
        results.sort(
            key=lambda flight: flight["price"]
        )

    return results
