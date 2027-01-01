import logging
import smtplib

from django.core.mail import send_mail

from .email_backend import EmailDeliveryError

logger = logging.getLogger(__name__)
DELIVERY_ERRORS = (EmailDeliveryError, OSError, smtplib.SMTPException)


def send_transactional_email(subject, body, from_email, recipients, *, workflow):
    try:
        return bool(
            send_mail(
                subject,
                body,
                from_email,
                recipients,
                fail_silently=False,
            )
        )
    except DELIVERY_ERRORS as error:
        logger.warning(
            "Transactional email delivery failed.",
            extra={
                "email_workflow": workflow,
                "email_error_type": type(error).__name__,
            },
        )
        return False
