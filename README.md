# Rental Marketplace Backend

A Django modular monolith foundation for a hybrid rental marketplace. The initial setup provides Django REST Framework, PostgreSQL/PostGIS, Redis, Celery worker and Beat, private RustFS S3-compatible local storage, health/readiness checks, pytest, Ruff, and OpenAPI. Phase 1 adds email-based accounts, JWT authentication, workspace membership and location-scoped authorization, invitations, and an audit foundation. Catalog, booking, payment, and other later-phase business modules are not included.

“Locality-first discovery” means prioritizing nearby rental listings in search. It does not imply offline use or offline synchronization; the API is online-oriented.

See [`docs/`](docs/README.md) for the approved architecture baseline, schema, contracts, security requirements, and roadmap.

## Windows local setup

Requirements: Windows 10/11 and Docker Desktop with the Linux container engine running. Docker Compose v2 is used through `docker compose`.

From the repository directory in PowerShell:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose up --build -d
docker compose ps
```

Wait for `postgres`, `redis`, `object-storage`, and the `web` health check to become healthy; `object-storage-init` should complete successfully. If continuing from a Phase 0 database where Django's built-in user migrations were already applied, use a new database for Phase 1. A custom email-based user model must be present before Django's first auth/admin migrations; the existing Phase 0 schema is not migrated in place. To preserve the old database, create a separate local one:

```powershell
docker compose exec postgres createdb -U rental rental_phase1
```

Then change only the database name in `DATABASE_URL` in `.env` to `rental_phase1` (keep its existing username, password, and host), recreate the app services with `docker compose up --build -d`, and run `docker compose exec web python manage.py migrate`. Do not remove the old database volume unless you have backed up anything you need.

For a fresh Phase 1 database, or after selecting the new database above, apply migrations:

```powershell
docker compose exec web python manage.py migrate
```

API liveness is at `http://localhost:8000/api/v1/health/`, readiness at `http://localhost:8000/api/v1/ready/`, OpenAPI JSON at `http://localhost:8000/api/schema/`, Swagger UI at `http://localhost:8000/api/docs/`, and the local email inbox at `http://localhost:8025/`. RustFS console is `http://localhost:9001/` (credentials from `.env.example`).

Accounts use email-only sign-in and verification; phone identity is deferred. Registration and password recovery email are captured by Mailpit locally. Create a workspace after verifying the account. The API includes workspace listing/creation, roles, invitations, memberships, location scopes, and permission grants; interactive operations and authentication can be inspected in Swagger UI. Locality-first discovery is the planned nearby-listing discovery model, not offline synchronization, and is not implemented in this phase.

Run Django system checks and tests in the web container:

```powershell
docker compose exec web python manage.py check
docker compose exec web python manage.py collectstatic --noinput
docker compose exec web pytest
docker compose exec web ruff check .
docker compose exec web ruff format --check .
```

To inspect service logs or stop the stack:

```powershell
docker compose logs -f web worker beat
docker compose down
```

To remove local database, Redis, and object-storage data as well:

```powershell
docker compose down --volumes
```

Do not use the sample credentials or `.env` values in a deployed environment. Keep `.env` untracked and set production secrets through the deployment secret manager.

The supported Windows development path runs Django and its GIS dependencies inside Docker. Keep the `.env` service hostnames as provided; they resolve on the Compose network.

## Production configuration validation

The Docker image collects Django static files during build. In a deployment environment, configure the required production settings and then run `python manage.py check --deploy` before release. Keep `DJANGO_SECRET_KEY` in the host's secret manager; never put production credentials in `.env.example` or the repository. Production must set the public API/frontend URLs, exact allowed hosts and CORS origins, `DJANGO_SECURE_SSL_REDIRECT=true`, managed database/Redis/S3 endpoints, and transactional email settings.

HSTS subdomain inclusion and preload are disabled by default. Django's deployment check will warn about these settings; enable them only after confirming every affected subdomain is permanently HTTPS-only and accepting the consequences of HSTS preload. The prior Phase 0 local database also cannot be upgraded in place to the custom email-based user model; use the separate-database procedure above rather than faking migrations or deleting existing data.

## Frontend

The React/TypeScript frontend connects to the implemented account and workspace APIs. Its Windows setup, environment variables, available API flows, and checks are documented in [`frontend/README.md`](frontend/README.md). Marketplace search, listings, bookings, and provider operations remain out of scope until their backend roadmap phases are implemented.
