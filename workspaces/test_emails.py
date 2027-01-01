from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from workspaces.emails import send_workspace_invitation


@override_settings(
    PUBLIC_API_URL="https://api.example.test",
    DEFAULT_FROM_EMAIL="Rental Marketplace <mail@example.test>",
)
class WorkspaceInvitationEmailTests(SimpleTestCase):
    @patch("workspaces.emails.send_transactional_email", return_value=True)
    def test_invitation_email_uses_the_common_transactional_delivery_service(self, send_email):
        invitation = SimpleNamespace(
            workspace=SimpleNamespace(display_name="Local Rentals"),
            email="invitee@example.test",
        )

        self.assertTrue(send_workspace_invitation(invitation, "opaque-invitation-token"))

        subject, body, from_email, recipients = send_email.call_args.args
        self.assertEqual(subject, "Invitation to Local Rentals")
        self.assertIn("https://api.example.test/api/v1/workspace-invitations/accept/", body)
        self.assertIn("opaque-invitation-token", body)
        self.assertEqual(from_email, "Rental Marketplace <mail@example.test>")
        self.assertEqual(recipients, ["invitee@example.test"])
        self.assertEqual(send_email.call_args.kwargs["workflow"], "workspace_invitation")
