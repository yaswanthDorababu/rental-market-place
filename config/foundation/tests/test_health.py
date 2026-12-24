from unittest.mock import patch

from botocore.exceptions import EndpointConnectionError
from django.test import Client, SimpleTestCase


class HealthEndpointTests(SimpleTestCase):
    def setUp(self):
        self.client = Client()

    def test_liveness_does_not_depend_on_external_services(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    @patch("config.foundation.views.default_storage")
    @patch("config.foundation.views.Redis.from_url")
    @patch("config.foundation.views.connection")
    def test_readiness_reports_available_dependencies(self, connection, redis_from_url, storage):
        redis_from_url.return_value.ping.return_value = True
        storage.connection.meta.client.head_bucket.return_value = {}
        response = self.client.get("/api/v1/ready/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ready")
        self.assertEqual(set(response.json()["checks"]), {"database", "redis", "object_storage"})

    @patch("config.foundation.views.default_storage")
    @patch("config.foundation.views.Redis.from_url")
    @patch("config.foundation.views.connection")
    def test_readiness_returns_503_if_dependency_is_unavailable(
        self, connection, redis_from_url, storage
    ):
        redis_from_url.return_value.ping.return_value = True
        storage.connection.meta.client.head_bucket.side_effect = EndpointConnectionError(
            endpoint_url="http://storage:9000"
        )
        response = self.client.get("/api/v1/ready/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["checks"]["object_storage"], "unavailable")


class FoundationEndpointTests(SimpleTestCase):
    def setUp(self):
        self.client = Client()

    def test_request_returns_correlation_id_header(self):
        response = self.client.get("/api/v1/health/")
        self.assertTrue(response["X-Correlation-ID"])

    def test_openapi_schema_and_swagger_ui_are_available(self):
        schema_response = self.client.get("/api/schema/")
        docs_response = self.client.get("/api/docs/")
        self.assertEqual(schema_response.status_code, 200)
        self.assertEqual(docs_response.status_code, 200)

    def test_jwt_token_endpoint_rejects_missing_credentials(self):
        response = self.client.post("/api/v1/auth/token/", {}, content_type="application/json")
        self.assertEqual(response.status_code, 400)
