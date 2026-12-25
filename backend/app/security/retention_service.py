from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.security.database_models import RetentionPolicy

RESOURCE_TYPES = {
    "dataset",
    "cleaning_output",
    "analytics_report",
    "integration_output",
    "audit_event",
}


def create_retention_policy(
    db: Session,
    owner_id: int,
    resource_type: str,
    retention_days: int,
    apply_to_outputs: bool = False,
):
    resource_type = resource_type.strip().lower()

    if resource_type not in RESOURCE_TYPES:
        raise ValueError("Unsupported resource type.")

    if retention_days < 1 or retention_days > 36500:
        raise ValueError("Retention days must be between 1 and 36500.")

    policy = db.query(RetentionPolicy).filter(
        RetentionPolicy.owner_id == owner_id,
        RetentionPolicy.resource_type == resource_type,
    ).first()

    if policy is None:
        policy = RetentionPolicy(
            owner_id=owner_id,
            resource_type=resource_type,
            retention_days=retention_days,
            enabled=True,
            apply_to_outputs=apply_to_outputs,
        )
        db.add(policy)
    else:
        policy.retention_days = retention_days
        policy.enabled = True
        policy.apply_to_outputs = apply_to_outputs
        policy.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(policy)
    return policy


def list_retention_policies(db: Session, owner_id: int):
    return db.query(RetentionPolicy).filter(
        RetentionPolicy.owner_id == owner_id
    ).order_by(RetentionPolicy.resource_type).all()


def evaluate_retention(
    created_at: datetime,
    retention_days: int,
    now: datetime | None = None,
):
    if created_at is None:
        return False

    now = now or datetime.now(timezone.utc)

    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    cutoff = now - timedelta(days=retention_days)
    return created_at <= cutoff


def get_retention_status(
    db: Session,
    owner_id: int,
    resource_type: str,
    created_at: datetime,
):
    policy = db.query(RetentionPolicy).filter(
        RetentionPolicy.owner_id == owner_id,
        RetentionPolicy.resource_type == resource_type,
        RetentionPolicy.enabled.is_(True),
    ).first()

    if policy is None:
        return {
            "policy_found": False,
            "eligible_for_review": False,
            "automatic_deletion": False,
        }

    return {
        "policy_found": True,
        "retention_days": policy.retention_days,
        "eligible_for_review": evaluate_retention(
            created_at,
            policy.retention_days,
        ),
        "automatic_deletion": False,
    }
