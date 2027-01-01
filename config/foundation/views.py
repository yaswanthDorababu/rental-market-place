from django.conf import settings
from django.db import connection
from django.db.utils import OperationalError
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from redis import Redis
from redis.exceptions import RedisError

from config.foundation.supabase_storage import (
    SupabaseStorageError,
    check_supabase_storage,
    is_supabase_storage_configured,
)


@require_GET
def health(request):
    return JsonResponse({"status": "ok"})


@require_GET
def readiness(request):
    checks = {}
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        checks["database"] = "ok"
    except OperationalError:
        checks["database"] = "unavailable"

    try:
        Redis.from_url(settings.REDIS_URL, socket_connect_timeout=1).ping()
        checks["redis"] = "ok"
    except RedisError:
        checks["redis"] = "unavailable"

    try:
        storage_configured = is_supabase_storage_configured()
        if storage_configured:
            check_supabase_storage()
            checks["supabase_storage"] = "ok"
        elif settings.OBJECT_STORAGE_REQUIRED:
            checks["supabase_storage"] = "unavailable"
        else:
            checks["supabase_storage"] = "not_required"
    except SupabaseStorageError:
        checks["supabase_storage"] = "unavailable"

    core_ready = checks["database"] == "ok" and checks["redis"] == "ok"
    storage_ready = checks["supabase_storage"] == "ok" if settings.OBJECT_STORAGE_REQUIRED else True
    ready = core_ready and storage_ready
    return JsonResponse(
        {"status": "ready" if ready else "not_ready", "checks": checks},
        status=200 if ready else 503,
    )
