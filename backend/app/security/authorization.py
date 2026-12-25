from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import DataSource
from app.security.database_models import DatasetAccessGrant, AuditEvent
from app.security.service import has_permission


def check_dataset_access(
    db: Session,
    user,
    source_id: int,
    permission: str = "read",
):
    source = db.get(DataSource, source_id)

    if source is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    roles = getattr(user, "security_roles", []) or ["viewer"]
    required_permission = {
        "read": "dataset:read",
        "write": "dataset:write",
        "admin": "dataset:grant",
    }.get(permission)
    if required_permission is None:
        raise HTTPException(status_code=400, detail="Invalid dataset permission.")

    # Ownership determines which dataset may be accessed; RBAC determines
    # which operation the authenticated user may perform on that dataset.
    if not has_permission(roles, required_permission):
        raise HTTPException(status_code=403, detail="Insufficient dataset permissions.")

    if source.owner_id == user.id or "admin" in roles:
        return source

    grant = db.query(DatasetAccessGrant).filter(
        DatasetAccessGrant.data_source_id == source_id,
        DatasetAccessGrant.grantee_user_id == user.id,
        DatasetAccessGrant.permission.in_(
            ["admin", "write", "read"] if permission == "read"
            else ["admin", "write"] if permission == "write"
            else ["admin"]
        ),
    ).all()
    now = datetime.now(timezone.utc)
    grant = next((g for g in grant if not g.expires_at or
                  (g.expires_at.replace(tzinfo=timezone.utc)
                   if g.expires_at.tzinfo is None else g.expires_at) > now), None)

    if grant is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    return source


def record_audit(
    db: Session,
    actor_id: int | None,
    action: str,
    target_type: str,
    target_id=None,
    outcome: str = "success",
    details: dict | None = None,
):
    db.add(AuditEvent(
        actor_user_id=actor_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        outcome=outcome,
        details=details or {},
    ))


def mask_value(value, strategy: str = "redact"):
    if value is None:
        return None

    value = str(value)

    if strategy == "redact":
        return "[REDACTED]"

    if strategy == "partial":
        if len(value) <= 4:
            return "*" * len(value)
        return value[:2] + "*" * (len(value) - 4) + value[-2:]

    if strategy == "email":
        if "@" not in value:
            return "[REDACTED]"
        local, domain = value.rsplit("@", 1)
        return (local[:1] + "***@" + domain) if local else "***@" + domain

    if strategy == "last4":
        return "*" * max(0, len(value) - 4) + value[-4:]

    raise ValueError("Unsupported masking strategy.")


def mask_record(record: dict, column_policies: dict):
    result = dict(record)

    for column, policy in column_policies.items():
        if column in result:
            result[column] = mask_value(
                result[column],
                policy.get("masking_strategy", "redact"),
            )

    return result
