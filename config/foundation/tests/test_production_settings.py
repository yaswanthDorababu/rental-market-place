import json
import os
import subprocess
import sys
from pathlib import Path

from django.test import Client, override_settings

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def load_production_settings(**overrides):
    environment = os.environ.copy()
    environment.update(
        {
            "DJANGO_SETTINGS_MODULE": "config.settings",
            "DJANGO_DEBUG": "false",
            "DJANGO_SECRET_KEY": "test-only-secret-key-" + ("x" * 64),
            "DJANGO_ALLOWED_HOSTS": "api.example.test",
            "DJANGO_CSRF_TRUSTED_ORIGINS": "https://api.example.test",
            "CORS_ALLOWED_ORIGINS": "https://app.example.test",
            "DJANGO_SECURE_SSL_REDIRECT": "true",
            "DJANGO_SESSION_COOKIE_SECURE": "true",
            "DJANGO_CSRF_COOKIE_SECURE": "true",
            "DJANGO_SECURE_HSTS_SECONDS": "31536000",
            "PUBLIC_API_URL": "https://api.example.test",
            "PUBLIC_FRONTEND_URL": "https://app.example.test",
            "SUPABASE_URL": "https://storage.example.test",
            "SUPABASE_SECRET_KEY": "test-only-storage-key",
            "OBJECT_STORAGE_REQUIRED": "true",
        }
    )
    environment.update(overrides)
    script = """
import json
from django.conf import settings
print(json.dumps({
    "debug": settings.DEBUG,
    "allowed_hosts": settings.ALLOWED_HOSTS,
    "csrf_trusted_origins": settings.CSRF_TRUSTED_ORIGINS,
    "cors_allowed_origins": settings.CORS_ALLOWED_ORIGINS,
    "cors_allow_all_origins": settings.CORS_ALLOW_ALL_ORIGINS,
    "cors_allow_credentials": settings.CORS_ALLOW_CREDENTIALS,
    "ssl_redirect": settings.SECURE_SSL_REDIRECT,
    "proxy_ssl_header": settings.SECURE_PROXY_SSL_HEADER,
    "session_cookie_secure": settings.SESSION_COOKIE_SECURE,
    "csrf_cookie_secure": settings.CSRF_COOKIE_SECURE,
    "hsts_seconds": settings.SECURE_HSTS_SECONDS,
    "hsts_include_subdomains": settings.SECURE_HSTS_INCLUDE_SUBDOMAINS,
    "content_type_nosniff": settings.SECURE_CONTENT_TYPE_NOSNIFF,
    "static_root": str(settings.STATIC_ROOT),
    "staticfiles_backend": settings.STORAGES["staticfiles"]["BACKEND"],
    "default_storage_backend": settings.STORAGES["default"]["BACKEND"],
    "object_storage_required": settings.OBJECT_STORAGE_REQUIRED,
    "storage_bucket": settings.SUPABASE_STORAGE_BUCKET,
    "middleware": settings.MIDDLEWARE,
}))
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=PROJECT_ROOT,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def test_production_secret_key_is_required():
    environment = os.environ.copy()
    environment.update(
        {
            "DJANGO_SETTINGS_MODULE": "config.settings",
            "DJANGO_DEBUG": "false",
            "DJANGO_SECRET_KEY": "",
            "DJANGO_ALLOWED_HOSTS": "api.example.test",
        }
    )

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from django.conf import settings; print(settings.SECRET_KEY)",
        ],
        cwd=PROJECT_ROOT,
        env=environment,
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0
    assert "DJANGO_SECRET_KEY is required when DJANGO_DEBUG is false." in result.stderr


def test_render_external_url_is_used_for_public_account_links():
    environment = os.environ.copy()
    environment.update(
        {
            "DJANGO_SETTINGS_MODULE": "config.settings",
            "DJANGO_DEBUG": "false",
            "DJANGO_SECRET_KEY": "test-only-secret-key-" + ("x" * 64),
            "DJANGO_ALLOWED_HOSTS": "rental.example.onrender.com",
            "RENDER_EXTERNAL_URL": "https://rental.example.onrender.com",
            "PUBLIC_API_URL": "",
            "PUBLIC_FRONTEND_URL": "",
        }
    )

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import json; from django.conf import settings; "
                "print(json.dumps([settings.PUBLIC_API_URL, settings.PUBLIC_FRONTEND_URL]))"
            ),
        ],
        cwd=PROJECT_ROOT,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )

    assert json.loads(result.stdout) == [
        "https://rental.example.onrender.com",
        "https://rental.example.onrender.com",
    ]


def test_wildcard_cors_origin_is_rejected():
    environment = os.environ.copy()
    environment.update(
        {
            "DJANGO_SETTINGS_MODULE": "config.settings",
            "DJANGO_DEBUG": "false",
            "DJANGO_SECRET_KEY": "test-only-secret-key-" + ("x" * 64),
            "DJANGO_ALLOWED_HOSTS": "api.example.test",
            "CORS_ALLOWED_ORIGINS": "*",
        }
    )

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from django.conf import settings; print(settings.CORS_ALLOWED_ORIGINS)",
        ],
        cwd=PROJECT_ROOT,
        env=environment,
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0
    assert "CORS_ALLOWED_ORIGINS must contain exact origins, not wildcards." in result.stderr


def test_production_security_and_host_settings():
    settings = load_production_settings()

    assert settings["debug"] is False
    assert settings["allowed_hosts"] == ["api.example.test"]
    assert settings["csrf_trusted_origins"] == ["https://api.example.test"]
    assert settings["cors_allowed_origins"] == ["https://app.example.test"]
    assert settings["cors_allow_all_origins"] is False
    assert settings["cors_allow_credentials"] is False
    assert settings["ssl_redirect"] is True
    assert settings["proxy_ssl_header"] == ["HTTP_X_FORWARDED_PROTO", "https"]
    assert settings["session_cookie_secure"] is True
    assert settings["csrf_cookie_secure"] is True
    assert settings["hsts_seconds"] == 31_536_000
    assert settings["hsts_include_subdomains"] is False
    assert settings["content_type_nosniff"] is True


def test_cors_allows_only_the_exact_configured_origin():
    client = Client()
    with override_settings(CORS_ALLOWED_ORIGINS=["https://app.example.test"]):
        allowed = client.get(
            "/api/v1/health/",
            HTTP_ORIGIN="https://app.example.test",
        )
        denied = client.get(
            "/api/v1/health/",
            HTTP_ORIGIN="https://attacker.example.test",
        )

    assert allowed.status_code == 200
    assert allowed["Access-Control-Allow-Origin"] == "https://app.example.test"
    assert "Access-Control-Allow-Credentials" not in allowed
    assert denied.status_code == 200
    assert "Access-Control-Allow-Origin" not in denied


def test_static_files_have_a_production_root_and_whitenoise_backend():
    settings = load_production_settings()

    assert settings["static_root"].endswith("staticfiles")
    assert (
        settings["staticfiles_backend"] == "whitenoise.storage.CompressedManifestStaticFilesStorage"
    )
    assert settings["middleware"].index("django.middleware.security.SecurityMiddleware") == 0
    assert settings["middleware"].index("whitenoise.middleware.WhiteNoiseMiddleware") == 1
    assert settings["middleware"].index("corsheaders.middleware.CorsMiddleware") < settings[
        "middleware"
    ].index("django.middleware.common.CommonMiddleware")


def test_production_requires_supabase_storage_by_default():
    settings = load_production_settings()
    expected_backend = "config.foundation.supabase_storage.SupabaseStorage"

    assert settings["default_storage_backend"] == expected_backend
    assert settings["object_storage_required"] is True
    assert settings["storage_bucket"] == "rental-marketplace-media"


def load_email_settings(**overrides):
    environment = os.environ.copy()
    environment.update(
        {
            "DJANGO_SETTINGS_MODULE": "config.settings",
            "DJANGO_DEBUG": "false",
            "DJANGO_SECRET_KEY": "test-only-secret-key-" + ("x" * 64),
            "DJANGO_ALLOWED_HOSTS": "api.example.test",
            "EMAIL_PROVIDER": "smtp",
            "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "RESEND_API_KEY": "test-only-resend-key",
        }
    )
    environment.update(overrides)
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import json; from django.conf import settings; "
                "print(json.dumps([settings.EMAIL_PROVIDER, settings.EMAIL_BACKEND]))"
            ),
        ],
        cwd=PROJECT_ROOT,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def test_email_provider_selects_resend_backend():
    assert load_email_settings(EMAIL_PROVIDER="resend") == [
        "resend",
        "config.foundation.email_backend.ResendEmailBackend",
    ]


def test_email_provider_preserves_mailpit_and_console_backends():
    assert load_email_settings(EMAIL_PROVIDER="smtp")[1] == (
        "django.core.mail.backends.smtp.EmailBackend"
    )
    assert load_email_settings(EMAIL_PROVIDER="console") == [
        "console",
        "django.core.mail.backends.console.EmailBackend",
    ]
