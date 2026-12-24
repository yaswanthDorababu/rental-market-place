from django.contrib import admin

from .models import (
    Membership,
    MembershipLocation,
    PermissionGrant,
    Role,
    Workspace,
    WorkspaceInvitation,
    WorkspaceLocation,
)


@admin.register(Workspace)
class WorkspaceAdmin(admin.ModelAdmin):
    list_display = ("display_name", "kind", "status", "created_by", "created_at")
    list_filter = ("kind", "status")
    search_fields = ("display_name", "created_by__email")
    readonly_fields = ("id", "created_by", "created_at", "updated_at")
    fields = ("id", "kind", "display_name", "status", "created_by", "created_at", "updated_at")
    ordering = ("display_name",)


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "workspace", "is_system")
    list_filter = ("is_system",)
    search_fields = ("name", "slug", "workspace__display_name")
    readonly_fields = ("id", "created_at", "updated_at")
    fields = (
        "id",
        "workspace",
        "slug",
        "name",
        "permission_codes",
        "is_system",
        "created_at",
        "updated_at",
    )


class MembershipLocationInline(admin.TabularInline):
    model = MembershipLocation
    extra = 0


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "workspace", "role", "status", "all_locations", "created_at")
    list_filter = ("status", "role")
    search_fields = ("user__email", "workspace__display_name")
    readonly_fields = ("id", "created_at", "updated_at", "revoked_at")
    inlines = (MembershipLocationInline,)


@admin.register(WorkspaceLocation)
class WorkspaceLocationAdmin(admin.ModelAdmin):
    list_display = ("name", "workspace", "timezone", "is_active", "created_at")
    list_filter = ("is_active", "workspace__kind")
    search_fields = ("name", "workspace__display_name")
    readonly_fields = ("id", "created_by", "created_at", "updated_at")


@admin.register(PermissionGrant)
class PermissionGrantAdmin(admin.ModelAdmin):
    list_display = ("membership", "permission_code", "effect", "location", "expires_at")
    list_filter = ("effect", "permission_code")
    search_fields = ("membership__user__email", "permission_code")
    readonly_fields = ("id", "granted_by", "created_at")


@admin.register(WorkspaceInvitation)
class WorkspaceInvitationAdmin(admin.ModelAdmin):
    list_display = ("email", "workspace", "role", "expires_at", "accepted_at", "revoked_at")
    list_filter = ("accepted_at", "revoked_at", "expires_at")
    search_fields = ("email", "workspace__display_name")
    readonly_fields = (
        "id",
        "token_hash",
        "invited_by",
        "created_at",
        "expires_at",
        "accepted_at",
        "revoked_at",
    )
