from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.contrib.gis.geos import Point
from django.core.validators import MaxValueValidator, MinValueValidator
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import (
    Membership,
    PermissionGrant,
    Role,
    Workspace,
    WorkspaceInvitation,
    WorkspaceLocation,
)
from .permissions import WORKSPACE_PERMISSION_CODES


class WorkspaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Workspace
        fields = ("id", "kind", "display_name", "status", "created_at", "updated_at")
        read_only_fields = fields


class WorkspaceCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Workspace
        fields = ("kind", "display_name")

    def validate_display_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("This field may not be blank.")
        return value


class WorkspaceUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Workspace
        fields = ("display_name",)

    def validate_display_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("This field may not be blank.")
        return value


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ("id", "slug", "name", "permission_codes")
        read_only_fields = fields


class MembershipSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(source="user.id", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    role_slug = serializers.SlugField(source="role.slug", read_only=True)
    location_ids = serializers.SerializerMethodField()

    class Meta:
        model = Membership
        fields = (
            "id",
            "user_id",
            "email",
            "role_slug",
            "status",
            "all_locations",
            "location_ids",
            "created_at",
            "revoked_at",
        )
        read_only_fields = fields

    @extend_schema_field(serializers.ListField(child=serializers.UUIDField()))
    def get_location_ids(self, membership):
        return list(membership.locations.values_list("id", flat=True))


class WorkspaceInvitationSerializer(serializers.ModelSerializer):
    role_slug = serializers.SlugField(source="role.slug", read_only=True)
    location_ids = serializers.SerializerMethodField()
    is_pending = serializers.BooleanField(read_only=True)

    class Meta:
        model = WorkspaceInvitation
        fields = (
            "id",
            "email",
            "role_slug",
            "all_locations",
            "location_ids",
            "expires_at",
            "accepted_at",
            "revoked_at",
            "is_pending",
        )
        read_only_fields = fields

    @extend_schema_field(serializers.ListField(child=serializers.UUIDField()))
    def get_location_ids(self, invitation):
        return list(invitation.locations.values_list("id", flat=True))


class InvitationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role_slug = serializers.SlugField()
    all_locations = serializers.BooleanField(default=False)
    location_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list,
    )

    def validate_email(self, value):
        return value.strip().casefold()

    def validate_location_ids(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Location IDs must be unique.")
        workspace = self.context["workspace"]
        if WorkspaceLocation.objects.filter(workspace=workspace, id__in=value).count() != len(
            value
        ):
            raise serializers.ValidationError("Every location must belong to this workspace.")
        return value

    def validate(self, attrs):
        if attrs["all_locations"] and attrs["location_ids"]:
            raise serializers.ValidationError(
                {"location_ids": "Do not specify location IDs when all_locations is true."}
            )
        return attrs


class MembershipUpdateSerializer(serializers.Serializer):
    role_slug = serializers.SlugField(required=False)
    all_locations = serializers.BooleanField(required=False)
    location_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
    )

    def validate_location_ids(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Location IDs must be unique.")
        workspace = self.context["workspace"]
        if WorkspaceLocation.objects.filter(workspace=workspace, id__in=value).count() != len(
            value
        ):
            raise serializers.ValidationError("Every location must belong to this workspace.")
        return value

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("At least one membership field is required.")
        if attrs.get("all_locations") and attrs.get("location_ids"):
            raise serializers.ValidationError(
                {"location_ids": "Do not specify location IDs when all_locations is true."}
            )
        return attrs


class AcceptInvitationSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=128, trim_whitespace=True)


class PermissionGrantCreateSerializer(serializers.Serializer):
    permission_code = serializers.ChoiceField(choices=WORKSPACE_PERMISSION_CODES)
    effect = serializers.ChoiceField(choices=PermissionGrant.Effect.choices)
    location_id = serializers.UUIDField(required=False, allow_null=True)
    expires_at = serializers.DateTimeField(required=False, allow_null=True)

    def validate_permission_code(self, value):
        if value not in WORKSPACE_PERMISSION_CODES:
            raise serializers.ValidationError("Unknown workspace permission code.")
        return value

    def validate_location_id(self, value):
        if value is None:
            return value
        workspace = self.context["workspace"]
        if not WorkspaceLocation.objects.filter(workspace=workspace, id=value).exists():
            raise serializers.ValidationError("The location must belong to this workspace.")
        return value

    def validate_expires_at(self, value):
        if value is not None and value <= timezone.now():
            raise serializers.ValidationError("The expiration must be in the future.")
        return value


class PermissionGrantSerializer(serializers.ModelSerializer):
    location_id = serializers.UUIDField(source="location.id", read_only=True)

    class Meta:
        model = PermissionGrant
        fields = ("id", "permission_code", "effect", "location_id", "expires_at", "created_at")
        read_only_fields = fields


class LocationSerializer(serializers.ModelSerializer):
    latitude = serializers.SerializerMethodField(allow_null=True)
    longitude = serializers.SerializerMethodField(allow_null=True)
    lat = serializers.DecimalField(
        max_digits=9,
        decimal_places=6,
        required=False,
        allow_null=True,
        write_only=True,
        validators=(MinValueValidator(-90), MaxValueValidator(90)),
    )
    lon = serializers.DecimalField(
        max_digits=9,
        decimal_places=6,
        required=False,
        allow_null=True,
        write_only=True,
        validators=(MinValueValidator(-180), MaxValueValidator(180)),
    )

    class Meta:
        model = WorkspaceLocation
        fields = (
            "id",
            "name",
            "latitude",
            "longitude",
            "lat",
            "lon",
            "timezone",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "latitude", "longitude", "is_active", "created_at", "updated_at")

    def validate_timezone(self, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise serializers.ValidationError("Enter a valid IANA timezone.") from None
        return value

    def validate(self, attrs):
        if ("lat" in attrs) != ("lon" in attrs):
            raise serializers.ValidationError("Latitude and longitude must be provided together.")
        return attrs

    def create(self, validated_data):
        latitude = validated_data.pop("lat", None)
        longitude = validated_data.pop("lon", None)
        if latitude is not None:
            validated_data["point"] = Point(float(longitude), float(latitude), srid=4326)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        latitude = validated_data.pop("lat", serializers.empty)
        longitude = validated_data.pop("lon", serializers.empty)
        if latitude is not serializers.empty:
            instance.point = (
                Point(float(longitude), float(latitude), srid=4326)
                if latitude is not None
                else None
            )
        return super().update(instance, validated_data)

    @extend_schema_field(OpenApiTypes.FLOAT)
    def get_latitude(self, location):
        return location.point.y if location.point else None

    @extend_schema_field(OpenApiTypes.FLOAT)
    def get_longitude(self, location):
        return location.point.x if location.point else None
