# ER-диаграмма SkyBooking

```mermaid
erDiagram
    users ||--o{ bookings : "оформляет"
    users ||--o{ itineraries : "владеет"
    itineraries o|--o{ bookings : "объединяет сегменты"
    airlines ||--o{ flight_schedules : "задаёт расписания"
    airlines ||--o{ flights : "выполняет"
    flight_schedules o|--o{ flights : "порождает экземпляры"
    flights ||--o{ bookings : "имеет"

    users {
        bigint id PK
        varchar username UK
        varchar email UK
        varchar password
        varchar first_name
        varchar last_name
        timestamptz last_login "NULL при отсутствии входа"
        timestamptz date_joined
        boolean is_active
        boolean is_staff
        boolean is_superuser
    }

    airlines {
        bigint id PK
        varchar name
        varchar country
        varchar code UK
    }

    flight_schedules {
        bigint id PK
        bigint airline_id FK
        varchar flight_number
        varchar departure_city
        varchar arrival_city
        varchar departure_airport
        varchar arrival_airport
        smallint weekday
        time departure_time
        integer duration_minutes
        numeric price
        integer total_seats
        smallint cancellation_hours
        date valid_from
        date valid_until "NULL для бессрочного расписания"
        boolean is_active
    }

    flights {
        bigint id PK
        bigint airline_id FK
        bigint schedule_id FK "NULL для рейса без расписания"
        varchar flight_number
        varchar departure_city
        varchar arrival_city
        varchar departure_airport
        varchar arrival_airport
        timestamptz departure_time
        timestamptz arrival_time
        numeric price
        integer total_seats
        smallint cancellation_hours
        varchar status
    }

    itineraries {
        bigint id PK
        bigint user_id FK
    }

    bookings {
        bigint id PK
        bigint user_id FK
        bigint flight_id FK
        bigint itinerary_id FK "NULL у прямой брони"
        smallint segment_order "1 или 2 у сегмента, иначе NULL"
        timestamptz booking_date
        timestamptz cancel_until
        numeric price
        varchar status
    }
```

`flight_schedules` хранит еженедельные шаблоны, а `flights` — вылеты
на конкретные даты. `itineraries` связывает две брони одного владельца,
а `bookings` хранит отдельную бронь рейса и фиксирует её цену и срок отмены.

Составные ограничения уникальности и правила для каждого атрибута описаны
в [техническом задании](ISSpecs.xml). [Транзакции](transactions.md)
обеспечивают вместимость, покупку двух сегментов и их совместную отмену.
Служебные таблицы Django, включая связи групп и разрешений, находятся
за пределами диаграммы предметной области.
