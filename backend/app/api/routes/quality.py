from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.storage_paths import resolve_stored_path
from app.database.connection import get_db
from app.models import DataSource
from app.data_quality.file_service import analyze_source_file
from app.security.service import get_current_user, require_permission
from app.security.authorization import check_dataset_access
from app.data_quality.repository import (
    load_quality_report,
    save_quality_report,
)


router = APIRouter(
    prefix="/api/v1/data-quality",
    tags=["Data Quality"],
)


@router.post(
    "/analyze/{file_id}",
    status_code=status.HTTP_201_CREATED,
)
def analyze_uploaded_file(
    file_id: int,
    current_user=Depends(require_permission('quality:run')),
    db: Session = Depends(get_db),
):
    source = (
        db.query(DataSource)
        .filter(DataSource.id == file_id)
        .first()
    )

    if source is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uploaded data source not found.",
        )

    check_dataset_access(db, current_user, source.id, "read")

    try:
        report = analyze_source_file(
            file_id=source.id,
            filename=source.filename,
            file_path=resolve_stored_path(source.file_path),
            source_format=source.file_type,
        )

        save_quality_report(report)

        return {
            "success": True,
            "message": "Data quality analysis completed.",
            "report": report.model_dump(mode="json"),
        }

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Data quality analysis failed.",
        )


@router.get("/reports/{report_id}/metrics")
def get_quality_metrics(
    report_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        report = load_quality_report(report_id)
        check_dataset_access(db, current_user, report.source_file_id, "read")
        return {
            "success": True,
            "report_id": str(report.report_id),
            "metrics": report.metrics.model_dump(mode="json"),
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )


@router.get("/reports/{report_id}")
def get_quality_report(
    report_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        report = load_quality_report(report_id)
        check_dataset_access(db, current_user, report.source_file_id, "read")

        return {
            "success": True,
            "report": report.model_dump(mode="json"),
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
