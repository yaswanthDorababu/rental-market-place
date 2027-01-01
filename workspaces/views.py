import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import record_event

from .emails import send_workspace_invitation
from .models import (
    Membership,
    MembershipLocation,
    PermissionGrant,
    Role,
    Workspace,
    WorkspaceInvitation,
    WorkspaceInvitationLocation,
    WorkspaceLocation,
)
from .permissions import has_workspace_permission
from .serializers import (
    AcceptInvitationSerializer,
    InvitationCreateSerializer,
    LocationSerializer,
    MembershipSerializer,
    MembershipUpdateSerializer,
    PermissionGrantCreateSerializer,
    PermissionGrantSerializer,
    RoleSerializer,
    WorkspaceCreateSerializer,
    WorkspaceInvitationSerializer,
    WorkspaceSerializer,
    WorkspaceUpdateSerializer,
)


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "The requested operation conflicts with current workspace state."
    default_code = "conflict"


class InvitationEmailUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "The invitation email could not be sent. Please try again."
    default_code = "invitation_email_unavailable"


def get_workspace_or_404(user, workspace_id):
    workspaces = Workspace.objects.filter(
        pk=workspace_id,
        status=Workspace.Status.ACTIVE,
        memberships__user=user,
        memberships__status=Membership.Status.ACTIVE,
    )
    if not user.is_staff:
        workspaces = workspaces.exclude(kind=Workspace.Kind.PLATFORM)
    return get_object_or_404(workspaces.distinct())


def require_workspace_permission(user, workspace, permission_code, location=None):
    if not has_workspace_permission(user, workspace, permission_code, location):
        raise PermissionDenied("You do not have permission for this workspace scope.")


def get_role(workspace, slug):
    return get_object_or_404(
        Role.objects.filter(Q(workspace__isnull=True) | Q(workspace=workspace)).order_by(
            "workspace__isnull"
        ),
        slug=slug,
    )


def check_location_assignment_permission(user, workspace, membership, location_ids, all_locations):
    if all_locations:
        if not membership.all_locations or not has_workspace_permission(
            user, workspace, "workspace.locations.assign"
        ):
            raise PermissionDenied("You cannot grant access to every workspace location.")
        return
    if membership.all_locations:
        return
    for location_id in location_ids:
        location = get_object_or_404(
            WorkspaceLocation,
            pk=location_id,
            workspace=workspace,
        )
        require_workspace_permission(
            user,
            workspace,
            "workspace.locations.assign",
            location,
        )


def check_target_membership_scope(actor_membership, target_membership):
    check_target_location_scope(
        actor_membership,
        target_membership.all_locations,
        target_membership.locations.values_list("pk", flat=True),
    )


def check_target_location_scope(actor_membership, all_locations, location_ids):
    if actor_membership.all_locations:
        return
    if all_locations:
        raise PermissionDenied("You cannot manage a member with broader location scope.")
    actor_locations = set(actor_membership.locations.values_list("pk", flat=True))
    target_locations = set(location_ids)
    if not target_locations or not target_locations.issubset(actor_locations):
        raise PermissionDenied("You cannot manage a member outside your location scope.")


def filter_memberships_to_actor_scope(memberships, actor_membership):
    if actor_membership.all_locations:
        return memberships
    actor_location_ids = list(actor_membership.locations.values_list("pk", flat=True))
    outside_scope = MembershipLocation.objects.filter(membership_id=OuterRef("pk")).exclude(
        location_id__in=actor_location_ids
    )
    return (
        memberships.filter(all_locations=False, locations__in=actor_location_ids)
        .filter(~Exists(outside_scope))
        .distinct()
    )


def filter_invitations_to_actor_scope(invitations, actor_membership):
    if actor_membership.all_locations:
        return invitations
    actor_location_ids = list(actor_membership.locations.values_list("pk", flat=True))
    outside_scope = WorkspaceInvitationLocation.objects.filter(
        invitation_id=OuterRef("pk")
    ).exclude(location_id__in=actor_location_ids)
    return (
        invitations.filter(all_locations=False, locations__in=actor_location_ids)
        .filter(~Exists(outside_scope))
        .distinct()
    )


class WorkspaceListCreateView(APIView):
    @extend_schema(
        operation_id="workspaces_list",
        responses=WorkspaceSerializer(many=True),
    )
    def get(self, request):
        workspaces = Workspace.objects.filter(
            memberships__user=request.user,
            memberships__status=Membership.Status.ACTIVE,
            status=Workspace.Status.ACTIVE,
        )
        if not request.user.is_staff:
            workspaces = workspaces.exclude(kind=Workspace.Kind.PLATFORM)
        return Response(WorkspaceSerializer(workspaces.distinct(), many=True).data)

    @extend_schema(
        operation_id="workspace_create",
        request=WorkspaceCreateSerializer,
        responses={201: WorkspaceSerializer},
    )
    def post(self, request):
        if request.user.email_verified_at is None:
            raise PermissionDenied("Verify your email before creating a workspace.")
        serializer = WorkspaceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        kind = serializer.validated_data["kind"]
        if kind == Workspace.Kind.PLATFORM and not request.user.is_staff:
            raise PermissionDenied("Only platform staff can create a platform workspace.")
        with transaction.atomic():
            workspace = serializer.save(created_by=request.user)
            owner_role = get_object_or_404(Role, workspace__isnull=True, slug="owner")
            Membership.objects.create(
                workspace=workspace,
                user=request.user,
                role=owner_role,
                status=Membership.Status.ACTIVE,
                all_locations=True,
                granted_by=request.user,
            )
            record_event(
                actor=request.user,
                action="workspace.created",
                target=workspace,
                workspace=workspace,
                request_id=getattr(request, "correlation_id", ""),
                metadata={"kind": workspace.kind},
            )
        return Response(WorkspaceSerializer(workspace).data, status=status.HTTP_201_CREATED)


class WorkspaceDetailView(APIView):
    @extend_schema(operation_id="workspace_retrieve", responses=WorkspaceSerializer)
    def get(self, request, workspace_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.read")
        return Response(WorkspaceSerializer(workspace).data)

    @extend_schema(
        operation_id="workspace_update",
        request=WorkspaceUpdateSerializer,
        responses=WorkspaceSerializer,
    )
    def patch(self, request, workspace_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.update")
        serializer = WorkspaceUpdateSerializer(workspace, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            serializer.save()
            record_event(
                actor=request.user,
                action="workspace.updated",
                target=workspace,
                workspace=workspace,
                request_id=getattr(request, "correlation_id", ""),
                metadata={"fields": sorted(serializer.validated_data)},
            )
        return Response(WorkspaceSerializer(workspace).data)


class WorkspaceRoleListView(APIView):
    @extend_schema(responses=RoleSerializer(many=True))
    def get(self, request, workspace_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.roles.read")
        roles = Role.objects.filter(Q(workspace__isnull=True) | Q(workspace=workspace))
        return Response(RoleSerializer(roles.order_by("name"), many=True).data)


class WorkspaceMembershipListCreateView(APIView):
    @extend_schema(responses=MembershipSerializer(many=True))
    def get(self, request, workspace_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.members.read")
        actor_membership = get_object_or_404(
            Membership,
            workspace=workspace,
            user=request.user,
            status=Membership.Status.ACTIVE,
        )
        memberships = filter_memberships_to_actor_scope(
            Membership.objects.filter(workspace=workspace), actor_membership
        ).select_related("user", "role")
        return Response(MembershipSerializer(memberships, many=True).data)

    @extend_schema(
        request=InvitationCreateSerializer,
        responses={201: WorkspaceInvitationSerializer},
    )
    def post(self, request, workspace_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.members.invite")
        actor_membership = get_object_or_404(
            Membership.objects.select_related("role"),
            workspace=workspace,
            user=request.user,
            status=Membership.Status.ACTIVE,
        )
        serializer = InvitationCreateSerializer(
            data=request.data,
            context={"workspace": workspace},
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        role = get_role(workspace, data["role_slug"])
        if role.slug == "owner":
            raise PermissionDenied("Workspace ownership cannot be granted by invitation.")
        check_location_assignment_permission(
            request.user,
            workspace,
            actor_membership,
            data["location_ids"],
            data["all_locations"],
        )
        active_membership = Membership.objects.filter(
            workspace=workspace,
            user__email=data["email"],
            status=Membership.Status.ACTIVE,
        ).exists()
        if active_membership:
            raise Conflict("This account is already a workspace member.")

        token = secrets.token_urlsafe(32)
        now = timezone.now()
        with transaction.atomic():
            pending_invitations = WorkspaceInvitation.objects.select_for_update().filter(
                workspace=workspace,
                email=data["email"],
                accepted_at__isnull=True,
                revoked_at__isnull=True,
                expires_at__gt=now,
            )
            for pending_invitation in pending_invitations:
                pending_invitation.revoked_at = now
                pending_invitation.save(update_fields=("revoked_at",))
                record_event(
                    actor=request.user,
                    action="workspace.invitation_superseded",
                    target=pending_invitation,
                    workspace=workspace,
                    request_id=getattr(request, "correlation_id", ""),
                )
            invitation = WorkspaceInvitation.objects.create(
                workspace=workspace,
                email=data["email"],
                role=role,
                token_hash=hashlib.sha256(token.encode()).hexdigest(),
                all_locations=data["all_locations"],
                invited_by=request.user,
                expires_at=now + timedelta(hours=settings.WORKSPACE_INVITATION_TTL_HOURS),
            )
            WorkspaceInvitationLocation.objects.bulk_create(
                [
                    WorkspaceInvitationLocation(invitation=invitation, location_id=location_id)
                    for location_id in data["location_ids"]
                ]
            )
            if not send_workspace_invitation(invitation, token):
                raise InvitationEmailUnavailable()
            record_event(
                actor=request.user,
                action="workspace.member_invited",
                target=invitation,
                workspace=workspace,
                request_id=getattr(request, "correlation_id", ""),
                metadata={"role": role.slug, "location_count": len(data["location_ids"])},
            )
        return Response(
            WorkspaceInvitationSerializer(invitation).data,
            status=status.HTTP_201_CREATED,
        )


class WorkspaceInvitationListView(APIView):
    @extend_schema(responses=WorkspaceInvitationSerializer(many=True))
    def get(self, request, workspace_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.members.read")
        actor_membership = get_object_or_404(
            Membership,
            workspace=workspace,
            user=request.user,
            status=Membership.Status.ACTIVE,
        )
        invitations = filter_invitations_to_actor_scope(
            WorkspaceInvitation.objects.filter(workspace=workspace), actor_membership
        ).select_related("role")
        return Response(WorkspaceInvitationSerializer(invitations, many=True).data)


class WorkspaceInvitationDetailView(APIView):
    @extend_schema(
        responses={204: OpenApiResponse(description="Invitation revoked.")},
    )
    def delete(self, request, workspace_id, invitation_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.members.revoke")
        invitation = get_object_or_404(
            WorkspaceInvitation,
            pk=invitation_id,
            workspace=workspace,
            accepted_at__isnull=True,
            revoked_at__isnull=True,
        )
        actor_membership = get_object_or_404(
            Membership,
            workspace=workspace,
            user=request.user,
            status=Membership.Status.ACTIVE,
        )
        check_target_location_scope(
            actor_membership,
            invitation.all_locations,
            invitation.locations.values_list("pk", flat=True),
        )
        with transaction.atomic():
            invitation.revoked_at = timezone.now()
            invitation.save(update_fields=("revoked_at",))
            record_event(
                actor=request.user,
                action="workspace.invitation_revoked",
                target=invitation,
                workspace=workspace,
                request_id=getattr(request, "correlation_id", ""),
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AcceptWorkspaceInvitationView(APIView):
    @extend_schema(
        request=AcceptInvitationSerializer,
        responses={201: MembershipSerializer, 200: MembershipSerializer},
    )
    def post(self, request):
        serializer = AcceptInvitationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token_hash = hashlib.sha256(serializer.validated_data["token"].encode()).hexdigest()
        with transaction.atomic():
            invitation = get_object_or_404(
                WorkspaceInvitation.objects.select_for_update().select_related(
                    "workspace", "role", "invited_by"
                ),
                token_hash=token_hash,
            )
            if invitation.email != request.user.email or request.user.email_verified_at is None:
                raise PermissionDenied("A verified account matching the invitation is required.")
            if invitation.accepted_at is not None:
                membership = get_object_or_404(
                    Membership,
                    workspace=invitation.workspace,
                    user=request.user,
                    status=Membership.Status.ACTIVE,
                )
                return Response(MembershipSerializer(membership).data)
            if invitation.revoked_at is not None or invitation.expires_at <= timezone.now():
                raise Conflict("This invitation is no longer valid.")

            membership = Membership.objects.filter(
                workspace=invitation.workspace,
                user=request.user,
            ).first()
            if membership and membership.status == Membership.Status.ACTIVE:
                invitation.accepted_at = timezone.now()
                invitation.save(update_fields=("accepted_at",))
                record_event(
                    actor=request.user,
                    action="workspace.invitation_accepted",
                    target=membership,
                    workspace=invitation.workspace,
                    request_id=getattr(request, "correlation_id", ""),
                    metadata={"role": membership.role.slug},
                )
                return Response(MembershipSerializer(membership).data)
            if membership:
                membership.role = invitation.role
                membership.status = Membership.Status.ACTIVE
                membership.all_locations = invitation.all_locations
                membership.granted_by = invitation.invited_by
                membership.revoked_at = None
                membership.save(
                    update_fields=(
                        "role",
                        "status",
                        "all_locations",
                        "granted_by",
                        "revoked_at",
                        "updated_at",
                    )
                )
                membership.locations.clear()
                membership.permission_grants.all().delete()
            else:
                membership = Membership.objects.create(
                    workspace=invitation.workspace,
                    user=request.user,
                    role=invitation.role,
                    all_locations=invitation.all_locations,
                    granted_by=invitation.invited_by,
                )
            MembershipLocation.objects.bulk_create(
                [
                    MembershipLocation(membership=membership, location_id=location_id)
                    for location_id in invitation.locations.values_list("id", flat=True)
                ]
            )
            invitation.accepted_at = timezone.now()
            invitation.save(update_fields=("accepted_at",))
            record_event(
                actor=request.user,
                action="workspace.invitation_accepted",
                target=membership,
                workspace=invitation.workspace,
                request_id=getattr(request, "correlation_id", ""),
                metadata={"role": invitation.role.slug},
            )
        return Response(
            MembershipSerializer(membership).data,
            status=status.HTTP_201_CREATED,
        )


class WorkspaceMembershipDetailView(APIView):
    @extend_schema(
        request=MembershipUpdateSerializer,
        responses=MembershipSerializer,
    )
    def patch(self, request, workspace_id, membership_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.members.update")
        actor_membership = get_object_or_404(
            Membership,
            workspace=workspace,
            user=request.user,
            status=Membership.Status.ACTIVE,
        )
        membership = get_object_or_404(
            Membership.objects.select_related("role"),
            pk=membership_id,
            workspace=workspace,
            status=Membership.Status.ACTIVE,
        )
        if membership.role.slug == "owner":
            raise PermissionDenied("Ownership cannot be modified through membership updates.")
        check_target_membership_scope(actor_membership, membership)

        serializer = MembershipUpdateSerializer(
            data=request.data,
            context={"workspace": workspace},
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            if "role_slug" in data:
                role = get_role(workspace, data["role_slug"])
                if role.slug == "owner":
                    raise PermissionDenied(
                        "Ownership cannot be granted through membership updates."
                    )
                membership.role = role
            if "all_locations" in data:
                check_location_assignment_permission(
                    request.user,
                    workspace,
                    actor_membership,
                    data.get("location_ids", []),
                    data["all_locations"],
                )
                membership.all_locations = data["all_locations"]
            if "location_ids" in data:
                if "all_locations" not in data:
                    membership.all_locations = False
                check_location_assignment_permission(
                    request.user,
                    workspace,
                    actor_membership,
                    data["location_ids"],
                    membership.all_locations,
                )
                membership.locations.set(data["location_ids"])
            elif data.get("all_locations") is True or (
                data.get("all_locations") is False and membership.all_locations
            ):
                membership.locations.clear()
            membership.save()
            record_event(
                actor=request.user,
                action="workspace.membership_updated",
                target=membership,
                workspace=workspace,
                request_id=getattr(request, "correlation_id", ""),
                metadata={"role": membership.role.slug},
            )
        return Response(MembershipSerializer(membership).data)

    @extend_schema(
        responses={204: OpenApiResponse(description="Membership revoked.")},
    )
    def delete(self, request, workspace_id, membership_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.members.revoke")
        actor_membership = get_object_or_404(
            Membership,
            workspace=workspace,
            user=request.user,
            status=Membership.Status.ACTIVE,
        )
        membership = get_object_or_404(
            Membership.objects.select_related("role"),
            pk=membership_id,
            workspace=workspace,
            status=Membership.Status.ACTIVE,
        )
        if membership.role.slug == "owner":
            raise PermissionDenied("The owner membership cannot be revoked.")
        check_target_membership_scope(actor_membership, membership)
        location_ids = list(membership.locations.values_list("id", flat=True))
        role_slug = membership.role.slug
        with transaction.atomic():
            membership.status = Membership.Status.REVOKED
            membership.revoked_at = timezone.now()
            membership.all_locations = False
            membership.save(update_fields=("status", "revoked_at", "all_locations", "updated_at"))
            membership.locations.clear()
            membership.permission_grants.all().delete()
            record_event(
                actor=request.user,
                action="workspace.membership_revoked",
                target=membership,
                workspace=workspace,
                request_id=getattr(request, "correlation_id", ""),
                metadata={"role": role_slug, "location_ids": [str(item) for item in location_ids]},
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkspacePermissionGrantListCreateView(APIView):
    @extend_schema(responses=PermissionGrantSerializer(many=True))
    def get(self, request, workspace_id, membership_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.members.read")
        membership = get_object_or_404(
            Membership,
            pk=membership_id,
            workspace=workspace,
        )
        actor_membership = get_object_or_404(
            Membership,
            workspace=workspace,
            user=request.user,
            status=Membership.Status.ACTIVE,
        )
        check_target_membership_scope(actor_membership, membership)
        grants = PermissionGrant.objects.filter(membership=membership).select_related("location")
        return Response(PermissionGrantSerializer(grants, many=True).data)

    @extend_schema(
        request=PermissionGrantCreateSerializer,
        responses={201: PermissionGrantSerializer},
    )
    def post(self, request, workspace_id, membership_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.members.update")
        actor_membership = get_object_or_404(
            Membership,
            workspace=workspace,
            user=request.user,
            status=Membership.Status.ACTIVE,
        )
        membership = get_object_or_404(
            Membership,
            pk=membership_id,
            workspace=workspace,
            status=Membership.Status.ACTIVE,
        )
        check_target_membership_scope(actor_membership, membership)
        serializer = PermissionGrantCreateSerializer(
            data=request.data,
            context={"workspace": workspace, "now": timezone.now()},
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        location = None
        if data.get("location_id"):
            location = get_object_or_404(
                WorkspaceLocation,
                pk=data["location_id"],
                workspace=workspace,
            )
            require_workspace_permission(
                request.user,
                workspace,
                "workspace.locations.assign",
                location,
            )
        elif not actor_membership.all_locations:
            raise PermissionDenied("Only workspace-wide managers can grant workspace-wide access.")
        with transaction.atomic():
            grant, _ = PermissionGrant.objects.update_or_create(
                membership=membership,
                permission_code=data["permission_code"],
                location=location,
                defaults={
                    "effect": data["effect"],
                    "expires_at": data.get("expires_at"),
                    "granted_by": request.user,
                },
            )
            record_event(
                actor=request.user,
                action="workspace.permission_granted",
                target=grant,
                workspace=workspace,
                request_id=getattr(request, "correlation_id", ""),
                metadata={
                    "permission_code": grant.permission_code,
                    "effect": grant.effect,
                    "location_id": str(location.pk) if location else None,
                },
            )
        return Response(PermissionGrantSerializer(grant).data, status=status.HTTP_201_CREATED)


class WorkspacePermissionGrantDetailView(APIView):
    @extend_schema(
        responses={204: OpenApiResponse(description="Permission grant revoked.")},
    )
    def delete(self, request, workspace_id, membership_id, grant_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.members.update")
        actor_membership = get_object_or_404(
            Membership,
            workspace=workspace,
            user=request.user,
            status=Membership.Status.ACTIVE,
        )
        membership = get_object_or_404(
            Membership,
            pk=membership_id,
            workspace=workspace,
        )
        check_target_membership_scope(actor_membership, membership)
        grant = get_object_or_404(
            PermissionGrant,
            pk=grant_id,
            membership_id=membership_id,
            membership__workspace=workspace,
        )
        with transaction.atomic():
            record_event(
                actor=request.user,
                action="workspace.permission_grant_revoked",
                target=grant,
                workspace=workspace,
                request_id=getattr(request, "correlation_id", ""),
                metadata={"permission_code": grant.permission_code},
            )
            grant.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkspaceLocationListCreateView(APIView):
    @extend_schema(responses=LocationSerializer(many=True))
    def get(self, request, workspace_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.locations.read")
        membership = get_object_or_404(
            Membership,
            workspace=workspace,
            user=request.user,
            status=Membership.Status.ACTIVE,
        )
        locations = WorkspaceLocation.objects.filter(workspace=workspace, is_active=True)
        if not membership.all_locations:
            locations = locations.filter(memberships=membership)
        return Response(LocationSerializer(locations.distinct(), many=True).data)

    @extend_schema(
        request=LocationSerializer,
        responses={201: LocationSerializer},
    )
    def post(self, request, workspace_id):
        workspace = get_workspace_or_404(request.user, workspace_id)
        require_workspace_permission(request.user, workspace, "workspace.locations.manage")
        membership = get_object_or_404(
            Membership,
            workspace=workspace,
            user=request.user,
            status=Membership.Status.ACTIVE,
        )
        if not membership.all_locations:
            raise PermissionDenied("Creating workspace locations requires workspace-wide scope.")
        serializer = LocationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            location = serializer.save(workspace=workspace, created_by=request.user)
            record_event(
                actor=request.user,
                action="workspace.location_created",
                target=location,
                workspace=workspace,
                request_id=getattr(request, "correlation_id", ""),
            )
        return Response(LocationSerializer(location).data, status=status.HTTP_201_CREATED)


class WorkspaceLocationDetailView(APIView):
    @extend_schema(responses=LocationSerializer)
    def get(self, request, location_id):
        location = get_object_or_404(
            WorkspaceLocation.objects.select_related("workspace"),
            pk=location_id,
            is_active=True,
            workspace__memberships__user=request.user,
            workspace__memberships__status=Membership.Status.ACTIVE,
            workspace__status=Workspace.Status.ACTIVE,
        )
        require_workspace_permission(
            request.user,
            location.workspace,
            "workspace.locations.read",
            location,
        )
        return Response(LocationSerializer(location).data)

    @extend_schema(request=LocationSerializer, responses=LocationSerializer)
    def patch(self, request, location_id):
        location = get_object_or_404(
            WorkspaceLocation.objects.select_related("workspace"),
            pk=location_id,
            is_active=True,
            workspace__memberships__user=request.user,
            workspace__memberships__status=Membership.Status.ACTIVE,
            workspace__status=Workspace.Status.ACTIVE,
        )
        require_workspace_permission(
            request.user,
            location.workspace,
            "workspace.locations.manage",
            location,
        )
        serializer = LocationSerializer(location, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            serializer.save()
            record_event(
                actor=request.user,
                action="workspace.location_updated",
                target=location,
                workspace=location.workspace,
                request_id=getattr(request, "correlation_id", ""),
                metadata={"fields": sorted(serializer.validated_data)},
            )
        return Response(LocationSerializer(location).data)
