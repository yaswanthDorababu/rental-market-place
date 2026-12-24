from django.contrib import admin

from .models import AuditEvent


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "actor", "workspace", "target_type", "target_id")
    list_filter = ("action", "created_at")
    search_fields = ("request_id", "target_type", "target_id")
    readonly_fields = (
        "id",
        "actor",
        "workspace",
        "action",
        "target_type",
        "target_id",
        "request_id",
        "reason",
        "metadata",
        "created_at",
    )
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
