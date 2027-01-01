import json

from django.conf import settings
from django.urls import reverse

from config.foundation.email_delivery import send_transactional_email


def send_workspace_invitation(invitation, token):
    endpoint = f"{settings.PUBLIC_API_URL.rstrip('/')}{reverse('workspace-invitation-accept')}"
    body = (
        f"You have been invited to join {invitation.workspace.display_name}.\n\n"
        f"Sign in with {invitation.email}, then POST to {endpoint} with:\n"
        f"{json.dumps({'token': token})}\n"
    )
    return send_transactional_email(
        f"Invitation to {invitation.workspace.display_name}",
        body,
        settings.DEFAULT_FROM_EMAIL,
        [invitation.email],
        workflow="workspace_invitation",
    )
