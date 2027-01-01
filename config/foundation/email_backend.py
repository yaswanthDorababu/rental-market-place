import base64
import logging
from email.message import Message

import httpx
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

logger = logging.getLogger(__name__)


class EmailDeliveryError(RuntimeError):
    pass


class ResendEmailBackend(BaseEmailBackend):
    api_url = "https://api.resend.com/emails"

    def __init__(self, fail_silently=False, api_key=None, timeout=None, **kwargs):
        super().__init__(fail_silently=fail_silently)
        configured_api_key = settings.RESEND_API_KEY if api_key is None else api_key
        self.api_key = configured_api_key.strip()
        self.timeout = settings.RESEND_API_TIMEOUT if timeout is None else timeout

    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        if not self.api_key:
            return self._fail("Resend API key is not configured.")

        sent_count = 0
        try:
            with httpx.Client(timeout=self.timeout) as client:
                for message in email_messages:
                    if not message.recipients():
                        continue
                    try:
                        response = client.post(
                            self.api_url,
                            headers={"Authorization": f"Bearer {self.api_key}"},
                            json=self._payload(message),
                        )
                    except httpx.HTTPError:
                        self._fail("Resend could not be reached or timed out.")
                        continue
                    if not 200 <= response.status_code < 300:
                        self._fail(f"Resend rejected the email with HTTP {response.status_code}.")
                        continue
                    sent_count += 1
        except httpx.HTTPError:
            return self._fail("Resend could not be reached or timed out.")
        return sent_count

    def _fail(self, message):
        logger.warning("Resend email delivery failed.")
        if self.fail_silently:
            return 0
        raise EmailDeliveryError(message) from None

    @staticmethod
    def _payload(message):
        payload = {
            "from": message.from_email or settings.DEFAULT_FROM_EMAIL,
            "to": list(message.to),
            "subject": message.subject,
        }
        if message.content_subtype == "html":
            payload["html"] = message.body
        else:
            payload["text"] = message.body
        if message.cc:
            payload["cc"] = list(message.cc)
        if message.bcc:
            payload["bcc"] = list(message.bcc)
        if message.reply_to:
            payload["reply_to"] = list(message.reply_to)
        if message.extra_headers:
            payload["headers"] = message.extra_headers

        html_content = next(
            (
                alternative.content
                for alternative in getattr(message, "alternatives", ())
                if alternative.mimetype == "text/html"
            ),
            None,
        )
        if html_content is not None and message.content_subtype != "html":
            payload["html"] = html_content

        attachments = [
            ResendEmailBackend._attachment(attachment) for attachment in message.attachments
        ]
        if attachments:
            payload["attachments"] = attachments
        return payload

    @staticmethod
    def _attachment(attachment):
        if isinstance(attachment, tuple) and len(attachment) == 3:
            filename, content, content_type = attachment
        elif isinstance(attachment, Message):
            filename = attachment.get_filename()
            content_type = attachment.get_content_type()
            content = attachment.get_payload(decode=True)
        else:
            raise EmailDeliveryError("This email attachment format is not supported.")

        if isinstance(content, str):
            content = content.encode()
        return {
            "filename": filename,
            "content": base64.b64encode(content).decode("ascii"),
            "content_type": content_type,
        }
