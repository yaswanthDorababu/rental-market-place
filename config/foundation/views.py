from botocore.exceptions import BotoCoreError
from django.conf import settings
from django.core.files.storage import default_storage
from django.db import connection
from django.db.utils import OperationalError
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from redis import Redis
from redis.exceptions import RedisError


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
        default_storage.connection.meta.client.head_bucket(Bucket=default_storage.bucket_name)
        checks["object_storage"] = "ok"
    except BotoCoreError:
        checks["object_storage"] = "unavailable"

    ready = all(value == "ok" for value in checks.values())
    return JsonResponse(
        {"status": "ready" if ready else "not_ready", "checks": checks},
        status=200 if ready else 503,
    )
