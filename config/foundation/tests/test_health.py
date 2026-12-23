from unittest.mock import patch

from django.test import Client, SimpleTestCase


class HealthEndpointTests(SimpleTestCase):
    def setUp(self):
        self.client = Client()

    def test_liveness_does_not_depend_on_external_services(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    @patch("config.foundation.views.S3Storage")
    @patch("config.foundation.views.Redis.from_url")
    @patch("config.foundation.views.connection.cursor")
    def test_readiness_reports_available_dependencies(self, cursor, redis_from_url, storage_class):
        cursor.return_value.__enter__.return_value = cursor.return_value
        redis_from_url.return_value.ping.return_value = True
        storage_class.return_value.connection.meta.client.head_bucket.return_value = {}
        response = self.client.get("/api/v1/ready/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ready")
        self.assertEqual(set(response.json()["checks"]), {"database", "redis", "object_storage"})

    @patch("config.foundation.views.S3Storage", side_effect=RuntimeError("storage unavailable"))
    @patch("config.foundation.views.Redis.from_url")
    @patch("config.foundation.views.connection.cursor")
    def test_readiness_returns_503_if_dependency_is_unavailable(
        self, cursor, redis_from_url, storage_class
    ):
        cursor.return_value.__enter__.return_value = cursor.return_value
        redis_from_url.return_value.ping.return_value = True
        response = self.client.get("/api/v1/ready/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["checks"]["object_storage"], "unavailable")
