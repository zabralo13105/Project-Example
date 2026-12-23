FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .

RUN python -m pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home --uid 10001 appuser \
    && install -d -o appuser -g appuser staticfiles

COPY --chown=appuser:appuser . .

USER appuser

EXPOSE 8000

CMD ["sh", "scripts/start-web.sh"]
