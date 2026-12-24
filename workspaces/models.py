import uuid

from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Workspace(models.Model):
    class Kind(models.TextChoices):
        INDIVIDUAL = "individual", "Individual"
        BUSINESS = "business", "Business"
        PLATFORM = "platform", "Platform"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    display_name = models.CharField(max_length=160)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_workspaces",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.display_name


class Role(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(
        Workspace,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="roles",
    )
    slug = models.SlugField(max_length=64)
    name = models.CharField(max_length=100)
    permission_codes = models.JSONField(default=list)
    is_system = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("slug",),
                condition=Q(workspace__isnull=True),
                name="workspaces_role_global_slug_uniq",
            ),
            models.UniqueConstraint(
                fields=("workspace", "slug"),
                condition=Q(workspace__isnull=False),
                name="workspaces_role_workspace_slug_uniq",
            ),
        ]

    def __str__(self):
        return self.name


class Membership(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        REVOKED = "revoked", "Revoked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(
        Workspace,
        on_delete=models.PROTECT,
        related_name="memberships",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="workspace_memberships",
    )
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="memberships")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    all_locations = models.BooleanField(default=False)
    locations = models.ManyToManyField(
        "workspaces.WorkspaceLocation",
        through="workspaces.MembershipLocation",
        related_name="memberships",
        blank=True,
    )
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="granted_workspace_memberships",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("workspace", "user"),
                name="workspaces_membership_workspace_user_uniq",
            )
        ]

    def __str__(self):
        return f"{self.user} in {self.workspace}"


class WorkspaceLocation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(
        Workspace,
        on_delete=models.PROTECT,
        related_name="locations",
    )
    name = models.CharField(max_length=160)
    point = gis_models.PointField(srid=4326, geography=True, null=True, blank=True)
    timezone = models.CharField(max_length=64, default="UTC")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_workspace_locations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.workspace})"


class MembershipLocation(models.Model):
    membership = models.ForeignKey(
        Membership,
        on_delete=models.CASCADE,
        related_name="location_scopes",
    )
    location = models.ForeignKey(
        WorkspaceLocation,
        on_delete=models.CASCADE,
        related_name="membership_scopes",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("membership", "location"),
                name="workspaces_membership_location_uniq",
            )
        ]


class PermissionGrant(models.Model):
    class Effect(models.TextChoices):
        ALLOW = "allow", "Allow"
        DENY = "deny", "Deny"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    membership = models.ForeignKey(
        Membership,
        on_delete=models.CASCADE,
        related_name="permission_grants",
    )
    permission_code = models.CharField(
        max_length=100,
        validators=[
            RegexValidator(
                regex=r"^[a-z][a-z0-9_.-]*$",
                message="Use a lowercase dotted permission code.",
            )
        ],
    )
    effect = models.CharField(max_length=8, choices=Effect.choices)
    location = models.ForeignKey(
        WorkspaceLocation,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="permission_grants",
    )
    expires_at = models.DateTimeField(null=True, blank=True)
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="issued_permission_grants",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("membership", "permission_code"),
                condition=Q(location__isnull=True),
                name="workspaces_grant_global_uniq",
            ),
            models.UniqueConstraint(
                fields=("membership", "permission_code", "location"),
                condition=Q(location__isnull=False),
                name="workspaces_grant_location_uniq",
            ),
        ]


class WorkspaceInvitation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(
        Workspace,
        on_delete=models.PROTECT,
        related_name="invitations",
    )
    email = models.EmailField(max_length=254)
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="invitations")
    token_hash = models.CharField(max_length=64, unique=True)
    all_locations = models.BooleanField(default=False)
    locations = models.ManyToManyField(
        "workspaces.WorkspaceLocation",
        through="workspaces.WorkspaceInvitationLocation",
        related_name="invitations",
        blank=True,
    )
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="workspace_invitations_sent",
    )
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.email = self.email.strip().casefold()
        super().save(*args, **kwargs)

    @property
    def is_pending(self):
        return (
            self.accepted_at is None
            and self.revoked_at is None
            and self.expires_at > timezone.now()
        )

    def __str__(self):
        return f"Invitation to {self.workspace}: {self.email}"


class WorkspaceInvitationLocation(models.Model):
    invitation = models.ForeignKey(
        WorkspaceInvitation,
        on_delete=models.CASCADE,
        related_name="location_scopes",
    )
    location = models.ForeignKey(
        WorkspaceLocation,
        on_delete=models.CASCADE,
        related_name="invitation_scopes",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("invitation", "location"),
                name="workspaces_invitation_location_uniq",
            )
        ]
