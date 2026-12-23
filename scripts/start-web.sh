#!/bin/sh
set -eu

python - <<'PY'
import os
from time import sleep

import psycopg


for attempt in range(30):
    try:
        with psycopg.connect(
            dbname=os.environ["POSTGRES_DB"],
            user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            host=os.environ["POSTGRES_HOST"],
            port=os.environ["POSTGRES_PORT"],
            connect_timeout=2,
        ):
            break
    except psycopg.OperationalError:
        if attempt == 29:
            raise SystemExit("Could not connect to PostgreSQL") from None
        sleep(1)
PY

python manage.py migrate --noinput
python manage.py collectstatic --noinput
exec python manage.py runserver 0.0.0.0:8000 --noreload
