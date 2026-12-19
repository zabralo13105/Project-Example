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
