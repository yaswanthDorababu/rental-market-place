from django.db import migrations

OWNER_PERMISSIONS = [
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
]
ANALYST_PERMISSIONS = [
    "workspace.read",
    "workspace.members.read",
    "workspace.locations.read",
    "workspace.roles.read",
]


def seed_global_roles(apps, schema_editor):
    Role = apps.get_model("workspaces", "Role")
    roles = (
        ("owner", "Workspace owner", OWNER_PERMISSIONS),
        ("administrator", "Administrator", OWNER_PERMISSIONS),
        ("read-only-analyst", "Read-only analyst", ANALYST_PERMISSIONS),
    )
    for slug, name, permission_codes in roles:
        Role.objects.get_or_create(
            workspace=None,
            slug=slug,
            defaults={
                "name": name,
                "permission_codes": permission_codes,
                "is_system": True,
            },
        )


class Migration(migrations.Migration):
    dependencies = [("workspaces", "0001_initial")]

    operations = [migrations.RunPython(seed_global_roles, migrations.RunPython.noop)]
