from pathlib import Path
import secrets
import re

# --------------------------------------------------
# 1. Configure secrets without displaying their values
# --------------------------------------------------
env_path = Path(".env")
env = env_path.read_text(encoding="utf-8") if env_path.exists() else ""

for key in ("UDIP_JWT_SECRET", "UDIP_SETUP_SECRET"):
    if not re.search(rf"(?m)^{key}=", env):
        env += ("\n" if env and not env.endswith("\n") else "")
        env += f"{key}={secrets.token_urlsafe(48)}\n"

env_path.write_text(env, encoding="utf-8")

# --------------------------------------------------
# 2. Create governance routes
# --------------------------------------------------
route_source = r'''
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.security.routes import get_db
from app.security.service import get_current_user
from app.security.authorization import check_dataset_access
from app.security.database_models import DatasetAccessGrant
from app.security.classification import (
    classify_dataset, classify_column,
    get_dataset_classification, get_column_classifications,
)
from app.security.audit_service import get_audit_events, count_audit_events
from app.security.retention_service import (
    create_retention_policy, list_retention_policies,
    get_retention_status,
)

router = APIRouter(prefix="/api/v1/governance", tags=["Governance"])


def steward(user):
    roles = set(getattr(user, "security_roles", []))
    if not roles.intersection({"admin", "data_steward"}):
        raise HTTPException(403, "Governance permission required")
    return user


def serialize(obj):
    if obj is None:
        return None
    return {
        c.name: (
            getattr(obj, c.name).isoformat()
            if isinstance(getattr(obj, c.name), datetime)
            else getattr(obj, c.name)
        )
        for c in obj.__table__.columns
    }


class GrantInput(BaseModel):
    grantee_user_id: int = Field(gt=0)
    permission: str = "read"
    expires_at: Optional[datetime] = None


class DatasetClassInput(BaseModel):
    classification: str
    description: Optional[str] = None


class ColumnClassInput(BaseModel):
    column_name: str = Field(min_length=1, max_length=255)
    classification: str
    masking_strategy: str = "redact"


class RetentionInput(BaseModel):
    resource_type: str
    retention_days: int = Field(gt=0, le=36500)
    apply_to_outputs: bool = False


@router.post("/datasets/{source_id}/grants")
def grant_dataset(
    source_id: int,
    body: GrantInput,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    steward(user)
    check_dataset_access(db, user, source_id, "write")

    if body.permission not in {"read", "write"}:
        raise HTTPException(400, "Invalid permission")

    if body.grantee_user_id == user.id:
        raise HTTPException(400, "Cannot grant access to yourself")

    if body.expires_at and body.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(400, "Expiry must be in the future")

    grant = db.query(DatasetAccessGrant).filter_by(
        data_source_id=source_id,
        grantee_user_id=body.grantee_user_id,
    ).first()

    if grant is None:
        grant = DatasetAccessGrant(
            data_source_id=source_id,
            grantee_user_id=body.grantee_user_id,
            granted_by=user.id,
            permission=body.permission,
            expires_at=body.expires_at,
        )
        db.add(grant)
    else:
        grant.permission = body.permission
        grant.expires_at = body.expires_at

    db.commit()
    db.refresh(grant)
    return serialize(grant)


@router.get("/datasets/{source_id}/grants")
def dataset_grants(
    source_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    steward(user)
    check_dataset_access(db, user, source_id, "write")
    rows = db.query(DatasetAccessGrant).filter_by(
        data_source_id=source_id
    ).all()
    return [serialize(x) for x in rows]


@router.delete("/grants/{grant_id}")
def revoke_grant(
    grant_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    steward(user)
    grant = db.query(DatasetAccessGrant).filter_by(id=grant_id).first()
    if grant is None:
        raise HTTPException(404, "Grant not found")

    check_dataset_access(db, user, grant.data_source_id, "write")
    db.delete(grant)
    db.commit()
    return {"status": "revoked", "grant_id": grant_id}


@router.put("/datasets/{source_id}/classification")
def set_dataset_class(
    source_id: int,
    body: DatasetClassInput,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    steward(user)
    check_dataset_access(db, user, source_id, "write")
    result = classify_dataset(
        db, source_id, body.classification, user.id, body.description
    )
    return serialize(result)


@router.get("/datasets/{source_id}/classification")
def read_dataset_class(
    source_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    check_dataset_access(db, user, source_id, "read")
    return serialize(get_dataset_classification(db, source_id))


@router.put("/datasets/{source_id}/columns/classification")
def set_column_class(
    source_id: int,
    body: ColumnClassInput,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    steward(user)
    check_dataset_access(db, user, source_id, "write")
    result = classify_column(
        db, source_id, body.column_name, body.classification,
        body.masking_strategy, user.id,
    )
    return serialize(result)


@router.get("/datasets/{source_id}/columns/classification")
def read_column_classes(
    source_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    check_dataset_access(db, user, source_id, "read")
    return [
        serialize(x)
        for x in get_column_classifications(db, source_id)
    ]


@router.get("/audit")
def audit_log(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    actor_user_id: Optional[int] = None,
    action: Optional[str] = None,
    outcome: Optional[str] = None,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    steward(user)
    rows = get_audit_events(
        db, limit, offset, actor_user_id, action, outcome
    )
    total = count_audit_events(db, actor_user_id, action, outcome)
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [serialize(x) for x in rows],
    }


@router.post("/retention")
def save_retention(
    body: RetentionInput,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    steward(user)
    result = create_retention_policy(
        db, user.id, body.resource_type,
        body.retention_days, body.apply_to_outputs,
    )
    return serialize(result)


@router.get("/retention")
def retention_policies(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    steward(user)
    return [
        serialize(x) for x in list_retention_policies(db, user.id)
    ]


@router.get("/retention/{resource_type}/status")
def retention_preview(
    resource_type: str,
    created_at: datetime,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    steward(user)
    result = get_retention_status(
        db, user.id, resource_type, created_at
    )
    return {
        "resource_type": resource_type,
        "status": str(result),
        "automatic_deletion": False,
    }
'''

Path("app/security/governance_routes.py").write_text(
    route_source.lstrip(), encoding="utf-8"
)

# --------------------------------------------------
# 3. Register router exactly once
# --------------------------------------------------
main_path = Path("app/main.py")
main = main_path.read_text(encoding="utf-8")

import_line = (
    "from app.security.governance_routes "
    "import router as governance_router"
)

if import_line not in main:
    main = import_line + "\n" + main

if "app.include_router(governance_router)" not in main:
    main += "\napp.include_router(governance_router)\n"

main_path.write_text(main, encoding="utf-8")

print("STEP 14 IMPLEMENTATION FILES: CREATED")
