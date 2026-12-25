from pathlib import Path
from app.core.storage_paths import resolve_stored_path, get_storage_directory

from sqlalchemy.orm import Session

from app.models import User, DataSource
from app.data_integration import repository


SUPPORTED_FORMATS = {
    "csv",
    "xlsx",
    "json",
    "txt",
    "pdf",
}


def validate_and_register_sources(
    db: Session,
    request,
):
    owner = db.get(User, request.owner_id)

    if owner is None:
        raise LookupError("User not found.")

    registered_sources = []

    for order, source_spec in enumerate(request.sources, start=1):

        source = db.get(DataSource, source_spec.source_file_id)

        if source is None:
            raise LookupError(
                f"Source file ID {source_spec.source_file_id} not found."
            )

        if source.status != "uploaded":
            raise ValueError(
                f"Source file ID {source.id} is not in uploaded status."
            )

        file_format = (source.file_type or "").lower().lstrip(".")

        if file_format not in SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported source format for file ID {source.id}: "
                f"{file_format}"
            )

        file_path = resolve_stored_path(source.file_path)

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Physical file is missing for source ID {source.id}."
            )

        registered_sources.append({
            "source_file_id": source.id,
            "source_order": order,
            "source_alias": source_spec.alias,
            "filename": source.filename,
            "file_type": file_format,
            "file_path": str(file_path.resolve()),
        })

    job = repository.create_job(
        db=db,
        operation=request.operation,
        configuration=request.configuration,
        sources=registered_sources,
    )

    return {
        "job_id": job.id,
        "operation": job.operation,
        "status": job.status,
        "owner_id": request.owner_id,
        "sources": registered_sources,
        "source_count": len(registered_sources),
        "created_at": job.created_at,
    }


def retrieve_job_sources(db: Session, job_id: str):
    job = repository.get_job(db, job_id)

    if job is None:
        raise LookupError("Integration job not found.")

    sources = repository.get_job_sources(db, job_id)

    return {
        "job_id": job.id,
        "operation": job.operation,
        "status": job.status,
        "sources": [
            {
                "source_file_id": item.source_file_id,
                "source_order": item.source_order,
                "alias": item.source_alias,
            }
            for item in sources
        ],
        "source_count": len(sources),
    }
