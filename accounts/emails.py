import json

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .tokens import email_verification_token


def _send_action_email(user, subject, action_path, token):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    endpoint = f"{settings.PUBLIC_API_URL.rstrip('/')}{reverse(action_path)}"
    body = (
        f"Use this one-time token with POST {endpoint}.\n\n"
        f"{json.dumps({'uid': uid, 'token': token})}\n"
    )
    send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)


def send_email_verification(user):
    token = email_verification_token.make_token(user)
    _send_action_email(
        user,
        "Verify your Rental Marketplace email",
        "email_verify",
        token,
    )


def send_password_reset(user):
    token = default_token_generator.make_token(user)
    _send_action_email(
        user,
        "Reset your Rental Marketplace password",
        "password_reset_confirm",
        token,
    )
