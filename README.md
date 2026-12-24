# Rental Marketplace Backend

A Django modular monolith foundation for a hybrid rental marketplace. The initial setup provides Django REST Framework, PostgreSQL/PostGIS, Redis, Celery worker and Beat, private RustFS S3-compatible local storage, health/readiness checks, pytest, Ruff, and OpenAPI. Domain/business modules and live payment integrations are intentionally not included in Phase 0.

“Locality-first discovery” means prioritizing nearby rental listings in search. It does not imply offline use or offline synchronization; the API is online-oriented.

See [`docs/`](docs/README.md) for the approved architecture baseline, schema, contracts, security requirements, and roadmap.

## Windows local setup

Requirements: Windows 10/11, Docker Desktop with the Linux container engine running, and Python 3.12 or newer. Docker must be available as `docker` in PowerShell. Docker Compose v2 is used through `docker compose`.

From the repository directory in PowerShell:

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps
```

Wait for `postgres`, `redis`, `object-storage`, and the `web` health check to become healthy; `object-storage-init` should complete successfully. The application is at `http://localhost:8000/`, readiness at `http://localhost:8000/api/v1/ready/`, OpenAPI JSON at `http://localhost:8000/api/schema/`, and Swagger UI at `http://localhost:8000/api/docs/`. RustFS console is `http://localhost:9001/` (credentials from `.env.example`).

Initialize Django's built-in admin/auth tables:

```powershell
docker compose exec web python manage.py migrate
```

Run Django system checks and tests in the web container:

```powershell
docker compose exec web python manage.py check
docker compose exec web pytest
docker compose exec web ruff check .
docker compose exec web ruff format --check .
```

The foundation defines no domain models, so there are no application migrations yet. When later phases add models, run migrations explicitly:

```powershell
docker compose exec web python manage.py makemigrations
docker compose exec web python manage.py migrate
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

## Direct Python checks (optional)

If using a local Python environment instead of the app container, create and activate a virtual environment, then:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
python -m pip install -e ".[dev]"
docker compose up -d postgres redis object-storage object-storage-init
python manage.py check
pytest
```

Direct Python runs need `.env` endpoints changed from Docker service hostnames to `localhost` (`postgres`, `redis`, and `object-storage` values). The container-based steps above work without changing the example file.
