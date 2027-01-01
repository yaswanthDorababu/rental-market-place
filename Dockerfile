FROM node:22-bookworm-slim AS frontend-build

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgdal36 \
    libgeos-c1t64 \
    libproj25 \
    libpq5 \
  && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml manage.py ./
COPY accounts/ ./accounts/
COPY audit/ ./audit/
COPY config/ ./config/
COPY workspaces/ ./workspaces/
COPY --from=frontend-build /frontend/dist/ ./frontend/dist/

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

CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --access-logfile -"]