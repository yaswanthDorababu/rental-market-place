# Rental Marketplace Backend

A Django modular monolith foundation for a hybrid rental marketplace. The initial setup provides Django REST Framework, PostgreSQL/PostGIS, Redis, Celery worker and Beat, private Supabase Storage integration, health/readiness checks, pytest, Ruff, and OpenAPI. Phase 1 adds email-based accounts, JWT authentication, workspace membership and location-scoped authorization, invitations, and an audit foundation. Catalog, booking, payment, and other later-phase business modules are not included.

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

Wait for `postgres`, `redis`, and the `web` health check to become healthy. Storage is optional for local development by default; configure a private Supabase bucket to exercise file operations. If continuing from a Phase 0 database where Django's built-in user migrations were already applied, use a new database for Phase 1. A custom email-based user model must be present before Django's first auth/admin migrations; the existing Phase 0 schema is not migrated in place. To preserve the old database, create a separate local one:

```powershell
docker compose exec postgres createdb -U rental rental_phase1
```

Then change only the database name in `DATABASE_URL` in `.env` to `rental_phase1` (keep its existing username, password, and host), recreate the app services with `docker compose up --build -d`, and run `docker compose exec web python manage.py migrate`. Do not remove the old database volume unless you have backed up anything you need.

For a fresh Phase 1 database, or after selecting the new database above, apply migrations:

```powershell
docker compose exec web python manage.py migrate
```

API liveness is at `http://localhost:8000/api/v1/health/`, readiness at `http://localhost:8000/api/v1/ready/`, OpenAPI JSON at `http://localhost:8000/api/schema/`, Swagger UI at `http://localhost:8000/api/docs/`, and the local email inbox at `http://localhost:8025/`.

Accounts use email-only sign-in and verification; phone identity is deferred. Registration, password recovery, and workspace invitation email are captured by Mailpit locally. Create a workspace after verifying the account. The API includes workspace listing/creation, roles, invitations, memberships, location scopes, and permission grants; interactive operations and authentication can be inspected in Swagger UI. Locality-first discovery is the planned nearby-listing discovery model, not offline synchronization, and is not implemented in this phase.

Email delivery defaults to local SMTP/Mailpit. Set `EMAIL_PROVIDER=console` to print development messages to the Django console. For production, set `EMAIL_PROVIDER=resend`, `RESEND_API_KEY`, and a verified-sender `DEFAULT_FROM_EMAIL`; keep the Resend key exclusively in backend environment secrets. `RESEND_API_TIMEOUT` controls the HTTP timeout in seconds.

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

To remove local database and Redis data as well:

```powershell
docker compose down --volumes
```

Do not use the sample credentials or `.env` values in a deployed environment. Keep `.env` untracked and set production secrets through the deployment secret manager.

The supported Windows development path runs Django and its GIS dependencies inside Docker. Keep the `.env` service hostnames as provided; they resolve on the Compose network. `OBJECT_STORAGE_REQUIRED=false` allows local API and readiness work without Supabase credentials; PostgreSQL and Redis remain mandatory.

### Native Windows backend (optional)

When running Django from `.venv-new` instead of Docker, keep Compose's `.env` unchanged and create a git-ignored `.env.local` with the local-only settings:

```dotenv
DATABASE_URL=postgis://rental_dev:YOUR_LOCAL_PASSWORD@127.0.0.1:5432/rental_marketplace_dev
OSGEO4W_ROOT=C:\Users\yaswanth\AppData\Local\Programs\OSGeo4W
REDIS_URL=redis://127.0.0.1:6379/0
CELERY_RESULT_BACKEND=redis://127.0.0.1:6379/1
OBJECT_STORAGE_REQUIRED=false
EMAIL_HOST=127.0.0.1
EMAIL_PORT=1025
EMAIL_PROVIDER=smtp
```

Start the local Redis and Mailpit dependencies from PowerShell at the repository root:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d redis mailpit
docker compose ps
docker compose exec redis redis-cli ping
```

The native PostgreSQL service already occupies port 5432, so do not start the Compose `postgres` service for this setup. The Redis and SMTP endpoint overrides above make native Django use host loopback rather than Compose-only service names. Mailpit captures local email at `http://127.0.0.1:8025/`; its SMTP port is published only on loopback. To test storage locally, create a **private** `rental-marketplace-media` bucket in Supabase and set `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and `OBJECT_STORAGE_REQUIRED=true` only in the ignored `.env.local`.

Create the `rental_dev` role with a local password, then create the separate `rental_marketplace_dev` database owned by that role. Run StackBuilder as Administrator and install the PostGIS extension package compatible with PostgreSQL 18 first; this project requires the server-side PostGIS extension, not only the OSGeo4W GDAL/GEOS client libraries. Then enable it in the new database with `CREATE EXTENSION postgis;`. Do not reuse the old Phase 0 database or the production database.

Use an elevated/authorized local PostgreSQL account to create the role and database. The PostgreSQL command-line tools prompt for passwords without putting them in command history:

```powershell
$pgBin = "C:\Program Files\PostgreSQL\18\bin"
& "$pgBin\createuser.exe" -h 127.0.0.1 -p 5432 -U postgres -P -W rental_dev
& "$pgBin\createdb.exe" -h 127.0.0.1 -p 5432 -U postgres -O rental_dev rental_marketplace_dev
& "$pgBin\psql.exe" -h 127.0.0.1 -p 5432 -U postgres -d rental_marketplace_dev -c "CREATE EXTENSION postgis;"
```

Replace `YOUR_LOCAL_PASSWORD` in `.env.local` with the new role's password (URL-encode special characters). Run checks and migrations only against this local database:

```powershell
.\.venv-new\Scripts\python.exe manage.py check
.\.venv-new\Scripts\python.exe manage.py migrate
.\.venv-new\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

The settings loader reads `.env.local` before `.env`, while already-exported process environment variables retain precedence. Restart Django after changing `.env.local` so it reloads the values. `.env.local` is excluded from Git and is not copied into the production Docker image.

With Django running, verify dependencies with `curl.exe http://127.0.0.1:8000/api/v1/ready/`; readiness should return HTTP 200 and report the database and Redis as `ok`. When storage is left unconfigured and optional, it reports `supabase_storage: not_required`; when configured, it checks that the bucket exists and is private.

## Production configuration validation

The Docker image builds the React frontend, serves it from the same origin as the Django API, and collects its assets with Django static files. In Render, the web service must use the **Docker** runtime and this repository's root `Dockerfile` (not a Python runtime with a Gunicorn start command). If the existing service was created as a native Python service, create a Docker web service from this repository; Render does not switch an existing service's runtime. The root URL serves the website, while `/api/v1/`, `/api/docs/`, and `/api/schema/` continue serving the API. Render's `RENDER_EXTERNAL_URL` is used as the default public frontend/API URL; set `PUBLIC_API_URL` and `PUBLIC_FRONTEND_URL` explicitly if using different service domains. Set `DJANGO_ALLOWED_HOSTS` to the exact Render hostname, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false`, `DJANGO_SECURE_SSL_REDIRECT=true`, production PostgreSQL/Redis settings, `EMAIL_PROVIDER=resend`, `RESEND_API_KEY`, a Resend-verified `DEFAULT_FROM_EMAIL`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_STORAGE_BUCKET`, and `OBJECT_STORAGE_REQUIRED=true` in the Render environment. Set `PUBLIC_FRONTEND_URL` to the website origin used for verification/password-reset links; `RESEND_API_TIMEOUT` is optional and defaults to 10 seconds. Create the storage bucket as private before enabling required storage; the application does not create buckets. Keep the Resend and Supabase secret keys backend-only and never put them in `VITE_*` variables, `.env.example`, or the repository. In a deployment environment, configure these settings and run `python manage.py check --deploy` before release.

HSTS subdomain inclusion and preload are disabled by default. Django's deployment check will warn about these settings; enable them only after confirming every affected subdomain is permanently HTTPS-only and accepting the consequences of HSTS preload. The prior Phase 0 local database also cannot be upgraded in place to the custom email-based user model; use the separate-database procedure above rather than faking migrations or deleting existing data.

## Frontend

The React/TypeScript frontend connects to the implemented account and workspace APIs. Its Windows setup, environment variables, available API flows, and checks are documented in [`frontend/README.md`](frontend/README.md). Marketplace search, listings, bookings, and provider operations remain out of scope until their backend roadmap phases are implemented.
