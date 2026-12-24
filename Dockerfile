FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgdal36 \
    libgeos-c1t64 \
    libproj25 \
    libpq5 \
  && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml README.md ./
COPY config ./config
RUN pip install --no-cache-dir ".[dev]"
COPY . .
RUN mkdir -p /app/celerybeat-data && useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000"]
