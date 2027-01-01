import base64
from email.mime.text import MIMEText
from unittest.mock import Mock, patch

import httpx
from django.core.mail import EmailMultiAlternatives
from django.test import SimpleTestCase, override_settings

from config.foundation.email_backend import EmailDeliveryError, ResendEmailBackend
from config.foundation.email_delivery import send_transactional_email


@override_settings(
    RESEND_API_KEY="test-resend-key",
    RESEND_API_TIMEOUT=7,
    DEFAULT_FROM_EMAIL="Rental Marketplace <mail@example.test>",
)
class ResendEmailBackendTests(SimpleTestCase):
    def setUp(self):
        self.client = Mock()
        self.client.__enter__ = Mock(return_value=self.client)
        self.client.__exit__ = Mock(return_value=False)
        self.client.post.return_value = Mock(status_code=202)
        self.client_patch = patch(
            "config.foundation.email_backend.httpx.Client",
            return_value=self.client,
        )
        self.client_patch.start()
        self.addCleanup(self.client_patch.stop)

    def test_sends_email_through_resend_https_api(self):
        message = EmailMultiAlternatives(
            "Verify your email",
            "Plain text verification body",
            to=["person@example.test"],
        )
        message.attach_alternative("<p>Verification</p>", "text/html")
        message.cc = ["copy@example.test"]
        message.reply_to = ["support@example.test"]

        sent = ResendEmailBackend().send_messages([message])

        self.assertEqual(sent, 1)
        self.client.post.assert_called_once_with(
            "https://api.resend.com/emails",
            headers={"Authorization": "Bearer test-resend-key"},
            json={
                "from": "Rental Marketplace <mail@example.test>",
                "to": ["person@example.test"],
                "cc": ["copy@example.test"],
                "reply_to": ["support@example.test"],
                "subject": "Verify your email",
                "text": "Plain text verification body",
                "html": "<p>Verification</p>",
            },
        )

    def test_encodes_attachments_for_resend(self):
        message = EmailMultiAlternatives(
            "Notice",
            "body",
            to=["person@example.test"],
            attachments=[("receipt.txt", "private text", "text/plain")],
        )
        self.assertEqual(
            ResendEmailBackend._payload(message)["attachments"],
            [
                {
                    "filename": "receipt.txt",
                    "content": base64.b64encode(b"private text").decode("ascii"),
                    "content_type": "text/plain",
                }
            ],
        )

    def test_supports_html_only_django_messages(self):
        message = EmailMultiAlternatives(
            "Notice",
            "<p>HTML content</p>",
            to=["person@example.test"],
        )
        message.content_subtype = "html"

        self.assertEqual(
            ResendEmailBackend._payload(message)["html"],
            "<p>HTML content</p>",
        )
        self.assertNotIn("text", ResendEmailBackend._payload(message))

    def test_encodes_mime_attachments_for_resend(self):
        attachment = MIMEText("private text")
        attachment.add_header("Content-Disposition", "attachment", filename="receipt.txt")
        payload = ResendEmailBackend._attachment(attachment)

        self.assertEqual(payload["filename"], "receipt.txt")
        self.assertEqual(payload["content_type"], "text/plain")
        self.assertEqual(
            base64.b64decode(payload["content"]),
            b"private text",
        )

    def test_rejects_resend_authentication_failure_without_exposing_key_or_message(self):
        self.client.post.return_value = Mock(status_code=401, text="invalid secret test-resend-key")
        message = EmailMultiAlternatives("Subject", "token=private", to=["person@example.test"])

        with self.assertRaises(EmailDeliveryError) as raised:
            ResendEmailBackend().send_messages([message])

        self.assertNotIn("test-resend-key", str(raised.exception))
        self.assertNotIn("private", str(raised.exception))

    def test_handles_api_timeout_without_exposing_request_details(self):
        self.client.post.side_effect = httpx.TimeoutException(
            "Bearer test-resend-key token=private"
        )
        message = EmailMultiAlternatives("Subject", "body", to=["person@example.test"])

        with self.assertRaises(EmailDeliveryError) as raised:
            ResendEmailBackend().send_messages([message])

        self.assertNotIn("test-resend-key", str(raised.exception))
        self.assertNotIn("private", str(raised.exception))

    @override_settings(RESEND_API_KEY="")
    def test_missing_api_key_fails_as_a_delivery_error(self):
        with self.assertRaisesMessage(EmailDeliveryError, "not configured"):
            ResendEmailBackend().send_messages(
                [EmailMultiAlternatives("Subject", "body", to=["person@example.test"])]
            )
        self.client.post.assert_not_called()

    def test_fail_silently_returns_zero_for_provider_failures(self):
        self.client.post.return_value = Mock(status_code=403)
        sent = ResendEmailBackend(fail_silently=True).send_messages(
            [EmailMultiAlternatives("Subject", "body", to=["person@example.test"])]
        )
        self.assertEqual(sent, 0)

    def test_fail_silently_continues_to_the_next_message(self):
        self.client.post.side_effect = [Mock(status_code=403), Mock(status_code=202)]
        sent = ResendEmailBackend(fail_silently=True).send_messages(
            [
                EmailMultiAlternatives("First", "body", to=["first@example.test"]),
                EmailMultiAlternatives("Second", "body", to=["second@example.test"]),
            ]
        )
        self.assertEqual(sent, 1)
        self.assertEqual(self.client.post.call_count, 2)

    def test_skips_messages_without_recipients(self):
        sent = ResendEmailBackend().send_messages([EmailMultiAlternatives("Subject", "body")])
        self.assertEqual(sent, 0)
        self.client.post.assert_not_called()

    def test_transactional_delivery_helper_logs_only_safe_failure_metadata(self):
        message = EmailMultiAlternatives("Subject", "token=private", to=["person@example.test"])
        with (
            patch(
                "config.foundation.email_delivery.send_mail",
                side_effect=EmailDeliveryError("Bearer test-resend-key token=private"),
            ),
            self.assertLogs("config.foundation.email_delivery", level="WARNING") as logs,
        ):
            sent = send_transactional_email(
                message.subject,
                message.body,
                "mail@example.test",
                ["person@example.test"],
                workflow="password_reset",
            )

        self.assertFalse(sent)
        self.assertNotIn("test-resend-key", "\n".join(logs.output))
        self.assertNotIn("private", "\n".join(logs.output))
