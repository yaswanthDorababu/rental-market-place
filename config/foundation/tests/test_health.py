from unittest.mock import patch

from django.test import Client, SimpleTestCase, override_settings

from config.foundation.supabase_storage import SupabaseStorageError


class HealthEndpointTests(SimpleTestCase):
    def setUp(self):
        self.client = Client()

    def test_liveness_does_not_depend_on_external_services(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    @override_settings(
        OBJECT_STORAGE_REQUIRED=False,
        SUPABASE_URL="",
        SUPABASE_SECRET_KEY="",
    )
    @patch("config.foundation.views.Redis.from_url")
    @patch("config.foundation.views.connection")
    def test_readiness_allows_unconfigured_optional_storage(self, connection, redis_from_url):
        redis_from_url.return_value.ping.return_value = True
        response = self.client.get("/api/v1/ready/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ready")
        self.assertEqual(
            response.json()["checks"],
            {
                "database": "ok",
                "redis": "ok",
                "supabase_storage": "not_required",
            },
        )

    @override_settings(
        OBJECT_STORAGE_REQUIRED=True,
        SUPABASE_URL="https://project.supabase.co",
        SUPABASE_SECRET_KEY="test-secret",
    )
    @patch("config.foundation.views.check_supabase_storage")
    @patch("config.foundation.views.Redis.from_url")
    @patch("config.foundation.views.connection")
    def test_readiness_reports_available_dependencies(
        self, connection, redis_from_url, check_storage
    ):
        redis_from_url.return_value.ping.return_value = True
        response = self.client.get("/api/v1/ready/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ready")
        self.assertEqual(
            set(response.json()["checks"]),
            {"database", "redis", "supabase_storage"},
        )
        self.assertEqual(response.json()["checks"]["supabase_storage"], "ok")
        check_storage.assert_called_once_with()

    @override_settings(
        OBJECT_STORAGE_REQUIRED=True,
        SUPABASE_URL="https://project.supabase.co",
        SUPABASE_SECRET_KEY="test-secret",
    )
    @patch(
        "config.foundation.views.check_supabase_storage",
        side_effect=SupabaseStorageError("bucket unavailable"),
    )
    @patch("config.foundation.views.Redis.from_url")
    @patch("config.foundation.views.connection")
    def test_readiness_returns_503_if_required_storage_is_unavailable(
        self, connection, redis_from_url, check_storage
    ):
        redis_from_url.return_value.ping.return_value = True
        response = self.client.get("/api/v1/ready/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["checks"]["supabase_storage"], "unavailable")

    @override_settings(
        OBJECT_STORAGE_REQUIRED=False,
        SUPABASE_URL="https://project.supabase.co",
        SUPABASE_SECRET_KEY="test-secret",
    )
    @patch(
        "config.foundation.views.check_supabase_storage",
        side_effect=SupabaseStorageError("bucket unavailable"),
    )
    @patch("config.foundation.views.Redis.from_url")
    @patch("config.foundation.views.connection")
    def test_optional_storage_outage_is_reported_without_blocking_readiness(
        self, connection, redis_from_url, check_storage
    ):
        redis_from_url.return_value.ping.return_value = True
        response = self.client.get("/api/v1/ready/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ready")
        self.assertEqual(response.json()["checks"]["supabase_storage"], "unavailable")

    @override_settings(
        OBJECT_STORAGE_REQUIRED=True,
        SUPABASE_URL="",
        SUPABASE_SECRET_KEY="",
    )
    @patch("config.foundation.views.Redis.from_url")
    @patch("config.foundation.views.connection")
    def test_required_storage_without_configuration_blocks_readiness(
        self, connection, redis_from_url
    ):
        redis_from_url.return_value.ping.return_value = True
        response = self.client.get("/api/v1/ready/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["checks"]["supabase_storage"], "unavailable")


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
