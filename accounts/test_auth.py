from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User


def action_from_email(body):
    link = next(line for line in body.splitlines() if line.startswith("http"))
    return parse_qs(urlparse(link).query)


@pytest.mark.django_db
def test_registration_requires_email_verification_before_jwt_login(settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    settings.PUBLIC_FRONTEND_URL = "https://market.example.test"
    client = APIClient()
    password = "A-Strong-Password-2026!"
    registration = client.post(
        "/api/v1/auth/register/",
        {"email": "Person@Example.com", "password": password},
        format="json",
    )

    assert registration.status_code == 201
    assert registration.data["email"] == "person@example.com"
    assert len(mail.outbox) == 1
    assert (
        client.post(
            "/api/v1/auth/token/",
            {"email": "person@example.com", "password": password},
            format="json",
        ).status_code
        == 401
    )

    verification_link = next(
        line for line in mail.outbox[0].body.splitlines() if line.startswith("http")
    )
    parsed_verification_link = urlparse(verification_link)
    assert parsed_verification_link.scheme == "https"
    assert parsed_verification_link.netloc == "market.example.test"
    assert parsed_verification_link.path == "/verify-email"
    action = {key: value[0] for key, value in action_from_email(mail.outbox[0].body).items()}
    verified = client.post(
        "/api/v1/auth/email/verify/",
        action,
        format="json",
    )
    assert verified.status_code == 200

    login = client.post(
        "/api/v1/auth/token/",
        {"email": "person@example.com", "password": password},
        format="json",
    )
    assert login.status_code == 200
    assert {"access", "refresh"} <= login.data.keys()


@pytest.mark.django_db
@patch("accounts.views.send_email_verification", side_effect=[False, True])
def test_failed_registration_email_keeps_account_and_allows_verification_resend(
    send_verification,
):
    client = APIClient()
    registration = client.post(
        "/api/v1/auth/register/",
        {
            "email": "retry@example.com",
            "password": "A-Strong-Password-2026!",
        },
        format="json",
    )

    assert registration.status_code == 201
    assert registration.data["verification_email_sent"] is False
    assert User.objects.filter(email="retry@example.com").exists()

    resend = client.post(
        "/api/v1/auth/email/resend-verification/",
        {"email": "retry@example.com"},
        format="json",
    )
    assert resend.status_code == 200
    assert send_verification.call_count == 2


@pytest.mark.django_db
def test_password_reset_and_rotating_refresh_revocation(settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    settings.PUBLIC_FRONTEND_URL = "https://market.example.test"
    user = User.objects.create_user("person@example.com", password="Initial-Password-2026!")
    user.email_verified_at = timezone.now()
    user.save(update_fields=("email_verified_at",))
    client = APIClient()
    initial_login = client.post(
        "/api/v1/auth/token/",
        {"email": user.email, "password": "Initial-Password-2026!"},
        format="json",
    )
    assert initial_login.status_code == 200

    reset_response = client.post(
        "/api/v1/auth/password-reset/",
        {"email": user.email},
        format="json",
    )
    assert reset_response.status_code == 200
    reset_link = next(line for line in mail.outbox[0].body.splitlines() if line.startswith("http"))
    parsed_reset_link = urlparse(reset_link)
    assert parsed_reset_link.scheme == "https"
    assert parsed_reset_link.netloc == "market.example.test"
    assert parsed_reset_link.path == "/reset-password"
    reset_action = {key: value[0] for key, value in action_from_email(mail.outbox[0].body).items()}
    reset_action["new_password"] = "Replacement-Password-2026!"
    assert (
        client.post(
            "/api/v1/auth/password-reset/confirm/",
            reset_action,
            format="json",
        ).status_code
        == 204
    )
    assert (
        client.post(
            "/api/v1/auth/refresh/",
            {"refresh": initial_login.data["refresh"]},
            format="json",
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/token/",
            {"email": user.email, "password": "Initial-Password-2026!"},
            format="json",
        ).status_code
        == 401
    )

    login = client.post(
        "/api/v1/auth/token/",
        {"email": user.email, "password": "Replacement-Password-2026!"},
        format="json",
    )
    assert login.status_code == 200
    original_refresh = login.data["refresh"]
    rotated = client.post(
        "/api/v1/auth/refresh/",
        {"refresh": original_refresh},
        format="json",
    )
    assert rotated.status_code == 200
    assert rotated.data["refresh"] != original_refresh
    assert (
        client.post(
            "/api/v1/auth/refresh/",
            {"refresh": original_refresh},
            format="json",
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/logout/",
            {"refresh": rotated.data["refresh"]},
            format="json",
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/auth/refresh/",
            {"refresh": rotated.data["refresh"]},
            format="json",
        ).status_code
        == 401
    )
