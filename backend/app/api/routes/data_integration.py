
from pathlib import Path
from app.core.storage_paths import resolve_stored_path, get_storage_directory

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from fastapi.responses import FileResponse
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.security.service import get_current_user, require_permission
from app.security.authorization import check_dataset_access
from app.security.masking import get_masking_policies, masked_csv_response

from app.data_integration.models import IntegrationJobCreate

from app.data_integration.service import (
    validate_and_register_sources,
    retrieve_job_sources,
)

from app.data_integration.repository import (
    get_job,
    get_result,
    get_result_by_job,
    get_lineage_by_result,
    get_job_sources,
    list_jobs,
)

from app.data_integration.execution_service import (
    execute_integration_job,
    OUTPUT_DIR,
)


router = APIRouter(
    prefix="/api/v1/data-integration",
    tags=["Universal Data Integration"],
)


def serialize_datetime(value):
    return value.isoformat() if value else None


def serialize_job(job):
    return {
        "id": job.id,
        "operation": job.operation,
        "status": job.status,
        "configuration": job.configuration,
        "error_message": job.error_message,
        "result_id": job.result_id,
        "created_at": serialize_datetime(job.created_at),
        "started_at": serialize_datetime(job.started_at),
        "completed_at": serialize_datetime(job.completed_at),
    }


def serialize_result(result):
    return {
        "id": result.id,
        "job_id": result.job_id,
        "artifact_format": result.artifact_format,
        "row_count": result.row_count,
        "column_count": result.column_count,
        "schema": result.schema_data,
        "details": result.result_details,
        "created_at": serialize_datetime(result.created_at),
    }


def serialize_lineage(record):
    return {
        "id": record.id,
        "job_id": record.job_id,
        "result_id": record.result_id,
        "source_file_id": record.source_file_id,
        "source_filename": record.source_filename,
        "source_format": record.source_format,
        "input_row_count": record.input_row_count,
        "output_row_count": record.output_row_count,
        "transformation_details": record.transformation_details,
        "created_at": serialize_datetime(record.created_at),
    }

def authorize_integration_job(db, job, current_user):
    if job is None:
        raise HTTPException(status_code=404, detail="Integration job not found.")

    sources = get_job_sources(db, job.id)
    if not sources:
        raise HTTPException(status_code=404, detail="Integration sources not found.")

    for source in sources:
        check_dataset_access(db, current_user, source.source_file_id, "read")

    return job


def authorize_integration_result(db, result, current_user):
    if result is None:
        raise HTTPException(status_code=404, detail="Integration result not found.")

    job = get_job(db, result.job_id)
    authorize_integration_job(db, job, current_user)
    return result



# ---------------------------------------------------------
# 1. REGISTER INTEGRATION JOB
# ---------------------------------------------------------

@router.post(
    "/jobs",
    status_code=status.HTTP_201_CREATED,
)
def create_integration_job(
    request: IntegrationJobCreate,
    current_user=Depends(require_permission("integration:run")),
    db: Session = Depends(get_db),
):
    try:
        for source in request.sources:
            check_dataset_access(
                db, current_user, source.source_file_id, "read"
            )

        secured_request = request.model_copy(
            update={"owner_id": current_user.id}
        )
        return validate_and_register_sources(db, secured_request)

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))

    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error))

    except FileNotFoundError as error:
        raise HTTPException(status_code=409, detail=str(error))

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Integration source registration failed.",
        )


# ---------------------------------------------------------
# 2. GET REGISTERED SOURCES
# ---------------------------------------------------------

@router.get("/jobs/{job_id}/sources")
def get_integration_sources(
    job_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        job = get_job(db, job_id)
        authorize_integration_job(db, job, current_user)
        return retrieve_job_sources(db, job_id)

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))


# ---------------------------------------------------------
# 3. EXECUTE INTEGRATION JOB
# ---------------------------------------------------------

@router.post("/jobs/{job_id}/execute")
def execute_job(
    job_id: str,
    current_user=Depends(require_permission("integration:run")),
    db: Session = Depends(get_db),
):
    job = get_job(db, job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Integration job not found.",
        )

    authorize_integration_job(db, job, current_user)

    try:
        result = execute_integration_job(db, job)

        return {
            "message": "Integration execution completed.",
            "job_id": job_id,
            "status": "completed",
            "result": serialize_result(result),
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))

    except FileNotFoundError as error:
        raise HTTPException(status_code=409, detail=str(error))

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Integration execution failed: {error}",
        )


# ---------------------------------------------------------
# 4. GET JOB DETAILS
# ---------------------------------------------------------

@router.get("/jobs/{job_id}")
def get_integration_job(
    job_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = get_job(db, job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Integration job not found.",
        )

    authorize_integration_job(db, job, current_user)
    return serialize_job(job)


# ---------------------------------------------------------
# 5. LIST INTEGRATION JOBS
# ---------------------------------------------------------

@router.get("/jobs")
def get_integration_jobs(
    source_file_id: int | None = Query(default=None, gt=0),
    job_status: str | None = Query(
        default=None,
        alias="status",
        pattern="^(queued|running|completed|failed)$",
    ),
    limit: int = Query(default=50, ge=1, le=100),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if source_file_id is not None:
        check_dataset_access(db, current_user, source_file_id, "read")

    candidates = list_jobs(
        db=db,
        source_file_id=source_file_id,
        status=job_status,
        limit=limit,
    )

    jobs = []
    for job in candidates:
        try:
            authorize_integration_job(db, job, current_user)
            jobs.append(job)
        except HTTPException:
            continue

    return {
        "count": len(jobs),
        "jobs": [serialize_job(job) for job in jobs],
    }


# ---------------------------------------------------------
# 6. GET RESULT BY RESULT ID
# ---------------------------------------------------------

@router.get("/results/{result_id}")
def get_integration_result(
    result_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = get_result(db, result_id)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Integration result not found.",
        )

    authorize_integration_result(db, result, current_user)
    return serialize_result(result)


# ---------------------------------------------------------
# 7. GET RESULT BY JOB ID
# ---------------------------------------------------------

@router.get("/jobs/{job_id}/result")
def get_job_result(
    job_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = get_job(db, job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Integration job not found.",
        )

    authorize_integration_job(db, job, current_user)
    result = get_result_by_job(db, job_id)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Integration result is not available.",
        )

    authorize_integration_result(db, result, current_user)
    return serialize_result(result)


# ---------------------------------------------------------
# 8. DOWNLOAD INTEGRATED DATASET
# ---------------------------------------------------------

@router.get("/results/{result_id}/download")
def download_integration_result(
    result_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = get_result(db, result_id)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Integration result not found.",
        )

    authorize_integration_result(db, result, current_user)

    try:
        output_root = get_storage_directory("integrated_outputs").resolve()
        artifact_path = resolve_stored_path(result.artifact_path).resolve()
        artifact_path.relative_to(output_root)

    except (ValueError, OSError):
        raise HTTPException(
            status_code=403,
            detail="Invalid integration artifact path.",
        )

    if not artifact_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Integration artifact does not exist.",
        )

    # Every contributing source dataset is considered.
    lineage_records = get_lineage_by_result(db, result_id)

    source_ids = {
        item.source_file_id
        for item in lineage_records
        if item.source_file_id is not None
    }

    policies = get_masking_policies(db, source_ids)

    response = masked_csv_response(artifact_path, policies)

    response.headers["Content-Disposition"] = (
        f'attachment; filename="{artifact_path.name}"'
    )

    return response


# ---------------------------------------------------------
# 9. GET DATA LINEAGE
# ---------------------------------------------------------

@router.get("/lineage/{result_id}")
def get_integration_lineage(
    result_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = get_result(db, result_id)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Integration result not found.",
        )

    authorize_integration_result(db, result, current_user)
    records = get_lineage_by_result(db, result_id)

    return {
        "result_id": result_id,
        "source_count": len(records),
        "lineage": [
            serialize_lineage(record)
            for record in records
        ],
    }
