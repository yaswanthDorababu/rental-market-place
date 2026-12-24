import json

from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse


def send_workspace_invitation(invitation, token):
    endpoint = f"{settings.PUBLIC_API_URL.rstrip('/')}{reverse('workspace-invitation-accept')}"
    body = (
        f"You have been invited to join {invitation.workspace.display_name}.\n\n"
        f"Sign in with {invitation.email}, then POST to {endpoint} with:\n"
        f"{json.dumps({'token': token})}\n"
    )
    send_mail(
        f"Invitation to {invitation.workspace.display_name}",
        body,
        settings.DEFAULT_FROM_EMAIL,
        [invitation.email],
        fail_silently=False,
    )
