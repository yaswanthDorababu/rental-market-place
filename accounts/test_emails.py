from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

from django.test import SimpleTestCase, override_settings

from accounts.emails import send_email_verification, send_password_reset
from accounts.models import User


@override_settings(
    PUBLIC_FRONTEND_URL="https://market.example.test/",
    DEFAULT_FROM_EMAIL="Rental Marketplace <mail@example.test>",
)
class AccountEmailTests(SimpleTestCase):
    def setUp(self):
        self.user = User(
            pk=uuid4(),
            email="person@example.test",
            password="hashed-password",
            is_active=True,
            email_verified_at=None,
        )

    @patch("accounts.emails.send_transactional_email", return_value=True)
    def test_verification_email_uses_public_frontend_url(self, send_email):
        self.assertTrue(send_email_verification(self.user))
        body = send_email.call_args.args[1]
        link = next(line for line in body.splitlines() if line.startswith("https://"))
        parsed_link = urlparse(link)

        self.assertEqual(parsed_link.netloc, "market.example.test")
        self.assertEqual(parsed_link.path, "/verify-email")
        self.assertEqual(set(parse_qs(parsed_link.query)), {"uid", "token"})

    @patch("accounts.emails.send_transactional_email", return_value=True)
    def test_password_reset_email_uses_public_frontend_url(self, send_email):
        self.assertTrue(send_password_reset(self.user))
        body = send_email.call_args.args[1]
        link = next(line for line in body.splitlines() if line.startswith("https://"))
        parsed_link = urlparse(link)

        self.assertEqual(parsed_link.netloc, "market.example.test")
        self.assertEqual(parsed_link.path, "/reset-password")
        self.assertEqual(set(parse_qs(parsed_link.query)), {"uid", "token"})
