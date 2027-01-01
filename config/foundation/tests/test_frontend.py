from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import Client, SimpleTestCase


class FrontendPageTests(SimpleTestCase):
    def setUp(self):
        self.client = Client()

    def test_home_and_react_routes_serve_the_built_frontend(self):
        with TemporaryDirectory() as directory:
            index = Path(directory) / "index.html"
            index.write_text("<!doctype html><div id='root'></div>", encoding="utf-8")

            with patch("config.urls.FRONTEND_INDEX", index):
                for url in (
                    "/",
                    "/login",
                    "/app/workspaces",
                    "/verify-email?uid=account-id&token=one-time",
                    "/reset-password?uid=account-id&token=one-time",
                ):
                    with self.subTest(url=url):
                        response = self.client.get(url)
                        self.assertEqual(response.status_code, 200)
                        self.assertEqual(response["Content-Type"], "text/html")
                        self.assertIn(
                            b"<div id='root'></div>",
                            b"".join(response.streaming_content),
                        )

    def test_home_keeps_api_status_response_when_frontend_bundle_is_absent(self):
        with TemporaryDirectory() as directory:
            missing_index = Path(directory) / "index.html"
            with patch("config.urls.FRONTEND_INDEX", missing_index):
                response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message"], "Rental Marketplace API is running")

    def test_unknown_api_route_remains_not_found(self):
        response = self.client.get("/api/v1/not-a-route/")

        self.assertEqual(response.status_code, 404)
