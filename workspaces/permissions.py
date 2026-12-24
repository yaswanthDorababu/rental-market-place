from django.db.models import Q
from django.utils import timezone

from .models import Membership, PermissionGrant, Workspace

WORKSPACE_PERMISSION_CODES = (
    "workspace.read",
    "workspace.update",
    "workspace.members.read",
    "workspace.members.invite",
    "workspace.members.update",
    "workspace.members.revoke",
    "workspace.locations.read",
    "workspace.locations.manage",
    "workspace.locations.assign",
    "workspace.roles.read",
)


def has_workspace_permission(user, workspace, permission_code, location=None):
    if (
        not user.is_authenticated
        or workspace.status != Workspace.Status.ACTIVE
        or (workspace.kind == Workspace.Kind.PLATFORM and not user.is_staff)
    ):
        return False

    membership = (
        Membership.objects.select_related("role")
        .filter(user=user, workspace=workspace, status=Membership.Status.ACTIVE)
        .first()
    )
    if membership is None:
        return False

    if location is not None:
        if location.workspace_id != workspace.id:
            return False
        has_location_scope = (
            membership.all_locations or membership.locations.filter(pk=location.pk).exists()
        )
        if not has_location_scope:
            has_location_scope = PermissionGrant.objects.filter(
                membership=membership,
                permission_code=permission_code,
                effect=PermissionGrant.Effect.ALLOW,
                location=location,
                expires_at__gt=timezone.now(),
            ).exists()
        if not has_location_scope:
            return False

    grant_scope = PermissionGrant.objects.filter(
        membership=membership,
        permission_code=permission_code,
    ).filter(Q(location__isnull=True) | Q(location=location))
    grant_scope = grant_scope.filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))
    if grant_scope.filter(effect=PermissionGrant.Effect.DENY).exists():
        return False
    if grant_scope.filter(effect=PermissionGrant.Effect.ALLOW).exists():
        return True

    return permission_code in membership.role.permission_codes
