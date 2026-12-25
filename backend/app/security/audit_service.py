from sqlalchemy.orm import Session

from app.security.database_models import AuditEvent


def write_audit_event(
    db: Session,
    actor_user_id: int | None,
    action: str,
    target_type: str,
    target_id=None,
    outcome: str = "success",
    details: dict | None = None,
):
    event = AuditEvent(
        actor_user_id=actor_user_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        outcome=outcome,
        details=details or {},
    )
    db.add(event)
    return event


def get_audit_events(
    db: Session,
    limit: int = 50,
    offset: int = 0,
    actor_user_id: int | None = None,
    action: str | None = None,
    outcome: str | None = None,
):
    limit = max(1, min(limit, 200))
    offset = max(0, offset)

    query = db.query(AuditEvent)

    if actor_user_id is not None:
        query = query.filter(
            AuditEvent.actor_user_id == actor_user_id
        )

    if action:
        query = query.filter(AuditEvent.action == action)

    if outcome:
        query = query.filter(AuditEvent.outcome == outcome)

    return (
        query.order_by(AuditEvent.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


def count_audit_events(
    db: Session,
    actor_user_id: int | None = None,
    action: str | None = None,
    outcome: str | None = None,
):
    query = db.query(AuditEvent)

    if actor_user_id is not None:
        query = query.filter(
            AuditEvent.actor_user_id == actor_user_id
        )

    if action:
        query = query.filter(AuditEvent.action == action)

    if outcome:
        query = query.filter(AuditEvent.outcome == outcome)

    return query.count()
