import json
from unittest.mock import patch

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from workspaces.models import (
    Membership,
    MembershipLocation,
    Role,
    Workspace,
    WorkspaceInvitation,
    WorkspaceInvitationLocation,
    WorkspaceLocation,
)


@pytest.mark.django_db
def test_user_can_create_multiple_workspaces_and_cannot_read_another_users_workspace():
    owner = User.objects.create_user("owner@example.com", password="Password-123!abc")
    owner.email_verified_at = timezone.now()
    owner.save(update_fields=("email_verified_at",))
    client = APIClient()
    client.force_authenticate(owner)

    first = client.post(
        "/api/v1/workspaces/",
        {"kind": "individual", "display_name": "First"},
        format="json",
    )
    second = client.post(
        "/api/v1/workspaces/",
        {"kind": "business", "display_name": "Second"},
        format="json",
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert len(client.get("/api/v1/workspaces/").data) == 2

    another_user = User.objects.create_user("other@example.com", password="Password-123!abc")
    another_user.email_verified_at = owner.email_verified_at
    another_user.save(update_fields=("email_verified_at",))
    other_client = APIClient()
    other_client.force_authenticate(another_user)
    assert other_client.get(f"/api/v1/workspaces/{first.data['id']}/").status_code == 404


@pytest.mark.django_db
def test_location_scoped_manager_cannot_list_or_manage_out_of_scope_members():
    owner = User.objects.create_user("owner@example.com", password="Password-123!abc")
    owner.email_verified_at = __import__("django.utils.timezone", fromlist=["now"]).now()
    owner.save(update_fields=("email_verified_at",))
    owner_client = APIClient()
    owner_client.force_authenticate(owner)
    response = owner_client.post(
        "/api/v1/workspaces/",
        {"kind": "business", "display_name": "Rental Team"},
        format="json",
    )
    workspace = Workspace.objects.get(pk=response.data["id"])

    location_a = WorkspaceLocation.objects.create(
        workspace=workspace,
        name="North",
        created_by=owner,
    )
    location_b = WorkspaceLocation.objects.create(
        workspace=workspace,
        name="South",
        created_by=owner,
    )
    manager = User.objects.create_user("manager@example.com", password="Password-123!abc")
    manager_role = Role.objects.create(
        slug="location-manager",
        name="Location manager",
        permission_codes=[
            "workspace.members.read",
            "workspace.members.update",
            "workspace.members.revoke",
            "workspace.locations.assign",
        ],
    )
    manager_membership = Membership.objects.create(
        workspace=workspace,
        user=manager,
        role=manager_role,
    )
    MembershipLocation.objects.create(membership=manager_membership, location=location_a)
    in_scope = User.objects.create_user("north@example.com", password="Password-123!abc")
    out_of_scope = User.objects.create_user("south@example.com", password="Password-123!abc")
    for user, location in ((in_scope, location_a), (out_of_scope, location_b)):
        membership = Membership.objects.create(
            workspace=workspace,
            user=user,
            role=manager_role,
        )
        MembershipLocation.objects.create(membership=membership, location=location)
    unassigned = User.objects.create_user("unassigned@example.com", password="Password-123!abc")
    Membership.objects.create(
        workspace=workspace,
        user=unassigned,
        role=manager_role,
    )

    manager_client = APIClient()
    manager_client.force_authenticate(manager)
    members = manager_client.get(f"/api/v1/workspaces/{workspace.pk}/memberships/")
    assert members.status_code == 200
    assert {item["email"] for item in members.data} == {
        manager.email,
        in_scope.email,
    }

    out_of_scope_membership = Membership.objects.get(workspace=workspace, user=out_of_scope)
    grants = manager_client.get(
        f"/api/v1/workspaces/{workspace.pk}/memberships/{out_of_scope_membership.pk}/permissions/"
    )
    assert grants.status_code == 403

    revoke = manager_client.delete(
        f"/api/v1/workspaces/{workspace.pk}/memberships/{out_of_scope_membership.pk}/"
    )
    assert revoke.status_code == 403


@pytest.mark.django_db
def test_workspace_invitation_acceptance_creates_scoped_membership(settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    owner = User.objects.create_user("owner@example.com", password="Password-123!abc")
    owner.email_verified_at = timezone.now()
    owner.save(update_fields=("email_verified_at",))
    owner_client = APIClient()
    owner_client.force_authenticate(owner)
    workspace_response = owner_client.post(
        "/api/v1/workspaces/",
        {"kind": "business", "display_name": "Rental Team"},
        format="json",
    )
    workspace = Workspace.objects.get(pk=workspace_response.data["id"])
    location = WorkspaceLocation.objects.create(
        workspace=workspace,
        name="North",
        created_by=owner,
    )
    invite_response = owner_client.post(
        f"/api/v1/workspaces/{workspace.pk}/memberships/",
        {
            "email": "member@example.com",
            "role_slug": "administrator",
            "location_ids": [str(location.pk)],
        },
        format="json",
    )
    assert invite_response.status_code == 201
    invitation = WorkspaceInvitation.objects.get(pk=invite_response.data["id"])
    assert WorkspaceInvitationLocation.objects.filter(
        invitation=invitation,
        location=location,
    ).exists()
    invitation_action = json.loads(
        next(line for line in mail.outbox[0].body.splitlines() if line.startswith("{"))
    )

    member = User.objects.create_user("member@example.com", password="Password-123!abc")
    member.email_verified_at = timezone.now()
    member.save(update_fields=("email_verified_at",))
    member_client = APIClient()
    member_client.force_authenticate(member)
    accepted = member_client.post(
        "/api/v1/workspace-invitations/accept/",
        invitation_action,
        format="json",
    )

    assert accepted.status_code == 201
    assert accepted.data["role_slug"] == "administrator"
    assert [str(item) for item in accepted.data["location_ids"]] == [str(location.pk)]


@pytest.mark.django_db
@patch("workspaces.views.send_workspace_invitation", return_value=False)
def test_invitation_email_failure_rolls_back_pending_invitation(send_invitation):
    owner = User.objects.create_user("owner-failure@example.com", password="Password-123!abc")
    owner.email_verified_at = timezone.now()
    owner.save(update_fields=("email_verified_at",))
    owner_client = APIClient()
    owner_client.force_authenticate(owner)
    workspace_response = owner_client.post(
        "/api/v1/workspaces/",
        {"kind": "business", "display_name": "Rental Team"},
        format="json",
    )
    workspace = Workspace.objects.get(pk=workspace_response.data["id"])

    response = owner_client.post(
        f"/api/v1/workspaces/{workspace.pk}/memberships/",
        {"email": "invite-failure@example.com", "role_slug": "administrator"},
        format="json",
    )

    assert response.status_code == 503
    assert not WorkspaceInvitation.objects.filter(
        workspace=workspace,
        email="invite-failure@example.com",
    ).exists()


@pytest.mark.django_db
def test_membership_location_patch_narrows_and_clears_scope():
    owner = User.objects.create_user("owner@example.com", password="Password-123!abc")
    owner.email_verified_at = timezone.now()
    owner.save(update_fields=("email_verified_at",))
    owner_client = APIClient()
    owner_client.force_authenticate(owner)
    workspace_response = owner_client.post(
        "/api/v1/workspaces/",
        {"kind": "business", "display_name": "Rental Team"},
        format="json",
    )
    workspace = Workspace.objects.get(pk=workspace_response.data["id"])
    location = WorkspaceLocation.objects.create(
        workspace=workspace,
        name="North",
        created_by=owner,
    )
    member = User.objects.create_user("member@example.com", password="Password-123!abc")
    membership = Membership.objects.create(
        workspace=workspace,
        user=member,
        role=Role.objects.get(workspace=None, slug="administrator"),
        all_locations=True,
    )

    narrowed = owner_client.patch(
        f"/api/v1/workspaces/{workspace.pk}/memberships/{membership.pk}/",
        {"location_ids": [str(location.pk)]},
        format="json",
    )
    assert narrowed.status_code == 200
    assert narrowed.data["all_locations"] is False
    assert [str(item) for item in narrowed.data["location_ids"]] == [str(location.pk)]

    widened = owner_client.patch(
        f"/api/v1/workspaces/{workspace.pk}/memberships/{membership.pk}/",
        {"all_locations": True},
        format="json",
    )
    assert widened.status_code == 200
    assert widened.data["all_locations"] is True
    assert widened.data["location_ids"] == []
