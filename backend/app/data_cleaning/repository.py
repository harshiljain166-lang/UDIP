from sqlalchemy.orm import Session

from app.data_cleaning.database_models import (
    CleaningJobRecord,
    CleaningResultRecord,
    CleaningLineageRecord,
)
from app.data_cleaning.models import (
    CleaningJob,
    CleaningResult,
    CleaningLineage,
)


def create_job(db: Session, job: CleaningJob):
    record = CleaningJobRecord(
        id=str(job.job_id),
        source_file_id=job.source_file_id,
        filename=job.filename,
        source_format=job.source_format,
        status=job.status,
        configuration=job.configuration.model_dump(mode="json"),
        operations=[],
        issues=[],
        error_message=job.error_message,
        created_at=job.created_at,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_job(db: Session, job_id: str):
    return db.get(CleaningJobRecord, job_id)


def list_jobs(
    db: Session,
    source_file_id: int | None = None,
    status: str | None = None,
    limit: int = 50,
):
    query = db.query(CleaningJobRecord)

    if source_file_id is not None:
        query = query.filter(
            CleaningJobRecord.source_file_id == source_file_id
        )

    if status is not None:
        query = query.filter(CleaningJobRecord.status == status)

    return (
        query.order_by(CleaningJobRecord.created_at.desc())
        .limit(limit)
        .all()
    )


def update_job(db: Session, record: CleaningJobRecord):
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def create_result(db: Session, result: CleaningResult):
    record = CleaningResultRecord(
        id=str(result.result_id),
        job_id=str(result.job_id),
        source_file_id=result.source_file_id,
        result_data=result.model_dump(mode="json"),
        created_at=result.created_at,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_result(db: Session, result_id: str):
    return db.get(CleaningResultRecord, result_id)


def create_lineage(db: Session, lineage: CleaningLineage):
    record = CleaningLineageRecord(
        id=str(lineage.lineage_id),
        job_id=str(lineage.job_id),
        result_id=str(lineage.result_id),
        lineage_data=lineage.model_dump(mode="json"),
        created_at=lineage.created_at,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_lineage_by_result(db: Session, result_id: str):
    return (
        db.query(CleaningLineageRecord)
        .filter(CleaningLineageRecord.result_id == result_id)
        .first()
    )
