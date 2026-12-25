from pathlib import Path
from app.core.storage_paths import resolve_stored_path, get_storage_directory
from uuid import UUID

from fastapi import (
    APIRouter, Depends, HTTPException, Query
)
from fastapi.responses import FileResponse
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models import DataSource
from app.data_cleaning.models import CleaningConfiguration, CleaningJob
from app.data_cleaning.validators import validate_cleaning_configuration
from app.data_cleaning.execution_service import (
    execute_cleaning_job, OUTPUT_DIR
)
from app.data_cleaning import repository
from app.data_cleaning.database_models import (
    CleaningJobRecord,
    CleaningResultRecord,
    CleaningLineageRecord,
)
from app.security.service import require_permission
from app.security.authorization import check_dataset_access
from app.security.masking import get_masking_policies, mask_nested_records, masked_csv_response


router = APIRouter(
    prefix="/api/v1/data-cleaning",
    tags=["Universal Data Cleaning"],
)


class CreateCleaningJobRequest(BaseModel):
    source_file_id: int = Field(gt=0)
    configuration: CleaningConfiguration = Field(
        default_factory=CleaningConfiguration
    )


def serialize_job(record):
    return {
        "job_id": record.id,
        "source_file_id": record.source_file_id,
        "filename": record.filename,
        "source_format": record.source_format,
        "status": record.status,
        "configuration": record.configuration,
        "operations": record.operations,
        "issues": record.issues,
        "result_id": record.result_id,
        "error_message": record.error_message,
        "created_at": record.created_at,
        "started_at": record.started_at,
        "completed_at": record.completed_at,
    }


def get_authorized_job(db, user, job_id):
    record = repository.get_job(db, job_id)

    if record is None:
        raise HTTPException(status_code=404, detail="Cleaning job not found.")

    check_dataset_access(
        db, user, record.source_file_id, permission="read"
    )
    return record


def get_authorized_result(db, user, result_id):
    record = repository.get_result(db, result_id)

    if record is None:
        raise HTTPException(
            status_code=404, detail="Cleaning result not found."
        )

    job = db.get(CleaningJobRecord, record.job_id)

    if job is None or job.source_file_id != record.source_file_id:
        raise HTTPException(
            status_code=404, detail="Cleaning result not found."
        )

    check_dataset_access(
        db, user, job.source_file_id, permission="read"
    )
    return record


def get_authorized_lineage(db, user, result_id):
    record = repository.get_lineage_by_result(db, result_id)

    if record is None:
        raise HTTPException(
            status_code=404, detail="Cleaning lineage not found."
        )

    job = db.get(CleaningJobRecord, record.job_id)

    if job is None:
        raise HTTPException(
            status_code=404, detail="Cleaning lineage not found."
        )

    check_dataset_access(
        db, user, job.source_file_id, permission="read"
    )
    return record


@router.post("/jobs", status_code=201)
def create_cleaning_job(
    request: CreateCleaningJobRequest,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("cleaning:run")),
):
    source = check_dataset_access(
        db, current_user, request.source_file_id, permission="read"
    )

    source_path = resolve_stored_path(source.file_path)

    if not source_path.exists() or not source_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Source file does not exist in storage.",
        )

    source_format = source_path.suffix.lower().lstrip(".")

    if source_format not in {"csv", "xlsx", "json"}:
        raise HTTPException(
            status_code=415,
            detail="Cleaning currently supports CSV, XLSX and JSON.",
        )

    try:
        from app.data_quality.file_service import load_tabular_dataframe

        dataframe = load_tabular_dataframe(source_path)

        validation = validate_cleaning_configuration(
            request.configuration,
            available_columns=list(dataframe.columns),
        )

        if not validation["valid"]:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Invalid cleaning configuration.",
                    "errors": validation["errors"],
                    "warnings": validation["warnings"],
                },
            )

        job = CleaningJob(
            source_file_id=source.id,
            filename=source.filename,
            source_format=source_format,
            configuration=request.configuration,
        )

        record = repository.create_job(db, job)

        return {
            "message": "Cleaning job created successfully.",
            "job": serialize_job(record),
            "configuration_warnings": validation["warnings"],
        }

    except HTTPException:
        raise
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create cleaning job. Check backend logs.",
        )


@router.post("/jobs/{job_id}/execute")
def execute_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("cleaning:run")),
):
    try:
        UUID(job_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid job ID.")

    record = get_authorized_job(db, current_user, job_id)

    if record.status != "queued":
        raise HTTPException(
            status_code=409,
            detail=f"Job cannot execute from status '{record.status}'.",
        )

    try:
        result = execute_cleaning_job(db, record)

        result_payload = result.model_dump(mode="json")
        policies = get_masking_policies(db, record.source_file_id)
        result_payload = mask_nested_records(result_payload, policies)

        return {
            "message": "Cleaning execution completed.",
            "job_id": job_id,
            "status": result.status,
            "result": result_payload,
        }

    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Cleaning execution failed: {str(exc)}",
        )


@router.get("/jobs")
def get_cleaning_jobs(
    source_file_id: int | None = Query(default=None, gt=0),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("dataset:read")),
):
    allowed_statuses = {
        "queued", "running", "completed",
        "completed_with_warnings", "failed", "cancelled",
    }

    if status is not None and status not in allowed_statuses:
        raise HTTPException(status_code=422, detail="Invalid job status.")

    if source_file_id is not None:
        check_dataset_access(
            db, current_user, source_file_id, permission="read"
        )

    records = repository.list_jobs(
        db,
        source_file_id=source_file_id,
        status=status,
        limit=limit,
    )

    visible_records = []

    for record in records:
        try:
            check_dataset_access(
                db, current_user, record.source_file_id, permission="read"
            )
            visible_records.append(record)
        except HTTPException as exc:
            if exc.status_code != 404:
                raise

    return {
        "total": len(visible_records),
        "jobs": [serialize_job(record) for record in visible_records],
    }



@router.get("/jobs/{job_id}")
def get_cleaning_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("dataset:read")),
):
    record = get_authorized_job(db, current_user, job_id)
    return serialize_job(record)


@router.get("/results/{result_id}")
def get_cleaning_result(
    result_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("dataset:read")),
):
    import copy

    record = get_authorized_result(db, current_user, result_id)
    policies = get_masking_policies(db, record.source_file_id)

    payload = copy.deepcopy(record.result_data)
    return mask_nested_records(payload, policies)


@router.get("/results/{result_id}/download")
def download_cleaned_result(
    result_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("dataset:read")),
):
    record = get_authorized_result(db, current_user, result_id)

    artifact_path = record.result_data.get("artifact_path")

    if not artifact_path:
        raise HTTPException(
            status_code=404,
            detail="Result has no downloadable artifact.",
        )

    output_root = get_storage_directory("cleaned_outputs").resolve()
    file_path = resolve_stored_path(artifact_path).resolve()

    try:
        file_path.relative_to(output_root)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid artifact storage path.",
        )

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Cleaned output file is missing.",
        )

    policies = get_masking_policies(db, record.source_file_id)
    response = masked_csv_response(file_path, policies)

    filename = Path(
        record.result_data.get("filename", "cleaned")
    ).stem + "_cleaned.csv"

    response.headers["Content-Disposition"] = (
        f'attachment; filename="{filename}"'
    )

    return response


@router.get("/lineage/{result_id}")
def get_cleaning_lineage(
    result_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("dataset:read")),
):
    record = get_authorized_lineage(db, current_user, result_id)
    return record.lineage_data
