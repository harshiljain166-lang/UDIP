from pathlib import Path

from fastapi import (
    APIRouter, UploadFile, File, Depends,
    HTTPException, Query, status
)
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.database.connection import get_db
from app.models import DataSource
from app.ingestion.storage import save_uploaded_file
from app.security.service import require_permission, has_permission
from app.security.database_models import DatasetAccessGrant

router = APIRouter(
    prefix="/api/v1/ingestion",
    tags=["Universal File Ingestion"]
)


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("dataset:write")),
):
    stored_file = None

    try:
        stored_file = await save_uploaded_file(file)

        data_source = DataSource(
            filename=stored_file["original_filename"],
            file_type=stored_file["extension"].lstrip("."),
            file_path=stored_file["file_path"],
            status="uploaded",
            owner_id=current_user.id,
        )

        db.add(data_source)
        db.commit()
        db.refresh(data_source)

        return {
            "message": "File uploaded successfully.",
            "data": {
                "file_id": data_source.id,
                "filename": data_source.filename,
                "file_type": data_source.file_type,
                "file_size_bytes": stored_file["file_size"],
                "sha256": stored_file["sha256"],
                "status": data_source.status,
            },
        }

    except HTTPException:
        raise

    except ValueError as error:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(error))

    except Exception:
        db.rollback()

        if stored_file:
            Path(stored_file["file_path"]).unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail="File ingestion failed. Check backend logs.",
        )



@router.get("/sources")
def list_accessible_sources(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("dataset:read")),
):
    """
    Return only datasets owned by or explicitly shared with the user.
    File-system paths and internal storage details are never exposed.
    """
    roles = getattr(current_user, "security_roles", []) or ["viewer"]

    if not has_permission(roles, "dataset:read"):
        raise HTTPException(
            status_code=403,
            detail="Insufficient dataset permissions.",
        )

    if "admin" in roles:
        query = db.query(DataSource)
    else:
        visible_ids = {
            row.id
            for row in db.query(DataSource.id).filter(
                DataSource.owner_id == current_user.id
            ).all()
        }

        grants = db.query(DatasetAccessGrant).filter(
            DatasetAccessGrant.grantee_user_id == current_user.id,
            DatasetAccessGrant.permission.in_(["read", "write", "admin"]),
        ).all()

        now = datetime.now(timezone.utc)

        for grant in grants:
            expiry = grant.expires_at
            if expiry is not None:
                if expiry.tzinfo is None:
                    expiry = expiry.replace(tzinfo=timezone.utc)
                if expiry <= now:
                    continue

            visible_ids.add(grant.data_source_id)

        if not visible_ids:
            return {"total": 0, "limit": limit, "offset": offset, "sources": []}

        query = db.query(DataSource).filter(
            DataSource.id.in_(visible_ids)
        )

    total = query.count()

    records = (
        query.order_by(DataSource.created_at.desc(), DataSource.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "sources": [
            {
                "file_id": item.id,
                "filename": item.filename,
                "file_type": item.file_type,
                "status": item.status,
                "owner_id": item.owner_id,
                "created_at": (
                    item.created_at.isoformat()
                    if item.created_at else None
                ),
            }
            for item in records
        ],
    }
