from pathlib import Path
from app.core.storage_paths import resolve_stored_path, get_storage_directory

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models import DataSource

from app.data_quality.file_service import load_tabular_dataframe
from app.data_analytics.schemas import (
    AnalyticsRequest,
    AnalyticsValidationResponse,
    AnalyticsExecutionResponse,
    AnalyticsReportResponse,
)
from app.data_analytics.execution_service import execute_analytics
from app.security.service import get_current_user, require_permission
from app.data_analytics.repository import (
    get_analysis,
    list_analyses,
)


router = APIRouter(
    prefix="/api/v1/analytics",
    tags=["Universal Data Analytics"],
)


def authenticated_owner_id(
    current_user=Depends(get_current_user),
):
    return current_user.id


def get_owned_source(
    db: Session,
    source_file_id: int,
    owner_id: int,
):
    source = db.scalar(
        select(DataSource).where(
            DataSource.id == source_file_id,
            DataSource.owner_id == owner_id,
        )
    )

    if source is None:
        raise HTTPException(
            status_code=404,
            detail="Source file not found for this owner.",
        )

    return source


def load_source_dataframe(source):
    source_path = resolve_stored_path(source.file_path)

    if not source_path.exists() or not source_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Source file does not exist in storage.",
        )

    try:
        return load_tabular_dataframe(str(source_path))
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


@router.post(
    "/validate",
    response_model=AnalyticsValidationResponse,
)
def validate_analytics_request(
    request: AnalyticsRequest,
    owner_id: int = Depends(authenticated_owner_id),
    authorized_user=Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    source = get_owned_source(
        db,
        request.source_file_id,
        owner_id,
    )

    dataframe = load_source_dataframe(source)

    if request.columns:
        missing = [
            column for column in request.columns
            if column not in dataframe.columns
        ]

        if missing:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown columns: {missing}",
            )

    return AnalyticsValidationResponse(
        valid=True,
        source_file_id=source.id,
        selected_sections=request.sections,
        selected_columns=request.columns,
        warnings=[],
    )


@router.post(
    "/reports",
    response_model=AnalyticsExecutionResponse,
)
def create_analytics_report(
    request: AnalyticsRequest,
    owner_id: int = Depends(authenticated_owner_id),
    authorized_user=Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    source = get_owned_source(
        db,
        request.source_file_id,
        owner_id,
    )

    record = execute_analytics(
        db=db,
        source=source,
        owner_id=owner_id,
        request=request,
    )

    report = record.report_data or {}
    dataset = report.get("dataset", {})

    return AnalyticsExecutionResponse(
        analysis_id=record.id,
        source_file_id=record.source_file_id,
        status=record.status,
        row_count=dataset.get("rows", 0),
        column_count=dataset.get("columns", 0),
        sections_completed=report.get("sections_included", []),
        results=report.get("sections", {}),
        warnings=[],
        error_message=record.error_message,
    )


@router.get(
    "/reports/{analysis_id}",
    response_model=AnalyticsReportResponse,
)
def get_analytics_report(
    analysis_id: str,
    owner_id: int = Depends(authenticated_owner_id),
    db: Session = Depends(get_db),
):
    record = get_analysis(
        db,
        analysis_id,
        owner_id,
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Analytics report not found.",
        )

    if record.status != "completed" or not record.report_data:
        raise HTTPException(
            status_code=409,
            detail={
                "status": record.status,
                "error": record.error_message,
            },
        )

    return AnalyticsReportResponse(
        analysis_id=record.id,
        source_file_id=record.source_file_id,
        generated_at=record.report_data["generated_at"],
        report=record.report_data,
    )


@router.get("/reports")
def get_analytics_report_history(
    owner_id: int = Depends(authenticated_owner_id),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    records = list_analyses(
        db,
        owner_id=owner_id,
        limit=limit,
        offset=offset,
    )

    return {
        "total_returned": len(records),
        "reports": [
            {
                "analysis_id": record.id,
                "source_file_id": record.source_file_id,
                "filename": record.filename,
                "status": record.status,
                "created_at": (
                    record.created_at.isoformat()
                    if record.created_at else None
                ),
                "completed_at": (
                    record.completed_at.isoformat()
                    if record.completed_at else None
                ),
                "error_message": record.error_message,
            }
            for record in records
        ],
    }
