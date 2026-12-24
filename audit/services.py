from .models import AuditEvent


def record_event(
    *,
    actor,
    action,
    target,
    request_id="",
    workspace=None,
    reason="",
    metadata=None,
):
    return AuditEvent.objects.create(
        actor=actor,
        action=action,
        target_type=target._meta.label_lower if target is not None else "system",
        target_id=target.pk if target is not None else None,
        request_id=request_id[:64],
        workspace=workspace,
        reason=reason,
        metadata=metadata or {},
    )
