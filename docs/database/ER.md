```mermaid
erDiagram
    users ||--o{ bookings : "оформляет"
    users ||--o{ itineraries : "владеет"
    itineraries o|--o{ bookings : "объединяет сегменты"
    airlines ||--o{ flights : "выполняет"
    flights ||--o{ bookings : "имеет"

    users {
        bigint id PK
        varchar username UK
        varchar email UK
        varchar password
    }

    airlines {
        bigint id PK
        varchar name
        varchar country
        varchar code UK
    }

    flights {
        bigint id PK
        bigint airline_id FK
        varchar flight_number
        varchar departure_city
        varchar arrival_city
        varchar departure_airport
        varchar arrival_airport
        timestamptz departure_time
        timestamptz arrival_time
        decimal price
        int total_seats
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
        bigint itinerary_id FK
        smallint segment_order
        timestamptz booking_date
        timestamptz cancel_until
        decimal price
        varchar status
    }
```

## Связи между сущностями

- airlines — flights: один ко многим.
- users — bookings: один ко многим.
- flights — bookings: один ко многим.
- Каждый маршрут в `itineraries` принадлежит одному пользователю.
  У пользователя может быть несколько маршрутов.
- Бронирование может быть самостоятельным или входить в один маршрут.
  Порядок перелётов задаёт `segment_order`. Цена и срок отмены каждого
  сегмента хранятся в `bookings.price` и `bookings.cancel_until`.

## Ограничения сегментов маршрута

| Ограничение PostgreSQL | Правило |
|---|---|
| `booking_valid_segment` | У прямой брони `itinerary_id` и `segment_order` равны `NULL`. У сегмента задан маршрут и номер 1 или 2. |
| `unique_itinerary_segment` | Номер сегмента уникален в пределах маршрута. |
| `unique_itinerary_flight` | Один рейс может встретиться в маршруте только один раз независимо от статуса брони. |

После миграции `booking.0007_itinerary_segments` существующие брони
остаются самостоятельными. Ограничения допускают от нуля до двух
сегментов в маршруте. При покупке сервис `create_itinerary` создаёт
ровно два сегмента и назначает им владельца маршрута в рамках
[одной транзакции](transactions.md#покупка-маршрута-с-пересадкой).

## Дополнительные ограничения

- Номер рейса вместе с авиакомпанией и временем отправления
  образует уникальную комбинацию.
- Пользователь не может иметь несколько подтвержденных
  бронирований одного рейса.
- Количество подтвержденных бронирований не может превышать
  вместимость рейса.
- Количество свободных мест вычисляется на основании
  подтвержденных бронирований.

На диаграмме отображены основные сущности предметной области.
Технические поля и таблицы Django опущены.
