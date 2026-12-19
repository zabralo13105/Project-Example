from datetime import date, timedelta


def get_sample_flights():
    tomorrow = date.today() + timedelta(days=1)

    return [
        {
            "id": 1,
            "airline": "Demo Air",
            "flight_number": "DA101",
            "departure_airport": "Москва (SVO)",
            "arrival_airport": "Казань (KZN)",
            "departure_date": tomorrow,
            "departure_time": "08:00",
            "arrival_time": "09:30",
            "price": 7500,
            "seats_available": 25,
        },
        {
            "id": 2,
            "airline": "Demo Air",
            "flight_number": "DA102",
            "departure_airport": "Москва (VKO)",
            "arrival_airport": "Казань (KZN)",
            "departure_date": tomorrow,
            "departure_time": "12:00",
            "arrival_time": "13:40",
            "price": 6200,
            "seats_available": 12,
        },
        {
            "id": 3,
            "airline": "Sky Demo",
            "flight_number": "SD201",
            "departure_airport": "Москва (SVO)",
            "arrival_airport": "Санкт-Петербург (LED)",
            "departure_date": tomorrow,
            "departure_time": "15:00",
            "arrival_time": "16:30",
            "price": 8500,
            "seats_available": 19,
        },
    ]
