```mermaid
erDiagram
    users ||--o{ bookings : "оформляет"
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

    bookings {
        bigint id PK
        bigint user_id FK
        bigint flight_id FK
        timestamptz booking_date
        decimal price
        varchar status
    }
```

## Связи между сущностями

- airlines — flights: один ко многим.
- users — bookings: один ко многим.
- flights — bookings: один ко многим.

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
