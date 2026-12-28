FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgdal36 \
    libgeos-c1t64 \
    libproj25 \
    libpq5 \
  && rm -rf /var/lib/apt/lists/*
COPY . .
ARG INSTALL_DEV_DEPENDENCIES=false
RUN if [ "$INSTALL_DEV_DEPENDENCIES" = "true" ]; then \
      pip install --no-cache-dir ".[dev]"; \
    else \
      pip install --no-cache-dir .; \
    fi
RUN DJANGO_DEBUG=true python manage.py collectstatic --noinput \
  && mkdir -p /app/celerybeat-data \
  && useradd --create-home appuser \
  && chown -R appuser:appuser /app
USER appuser
EXPOSE 8000
CMD ["sh", "-c", "exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --access-logfile -"]
