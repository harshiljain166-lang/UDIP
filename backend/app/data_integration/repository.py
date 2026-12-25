
from sqlalchemy.orm import Session

from app.data_integration.database_models import (
    IntegrationJobRecord,
    IntegrationJobSourceRecord,
    IntegrationResultRecord,
    IntegrationLineageRecord,
)


def create_job(
    db: Session,
    operation: str,
    configuration: dict,
    sources: list[dict],
) -> IntegrationJobRecord:

    job = IntegrationJobRecord(
        operation=operation,
        status="queued",
        configuration=configuration,
    )

    db.add(job)
    db.flush()

    for source in sources:
        db.add(
            IntegrationJobSourceRecord(
                job_id=job.id,
                source_file_id=source["source_file_id"],
                source_order=source["source_order"],
                source_alias=source.get("source_alias"),
            )
        )

    db.commit()
    db.refresh(job)

    return job


def get_job(db: Session, job_id: str):
    return db.get(IntegrationJobRecord, job_id)


def get_job_sources(db: Session, job_id: str):
    return (
        db.query(IntegrationJobSourceRecord)
        .filter(IntegrationJobSourceRecord.job_id == job_id)
        .order_by(IntegrationJobSourceRecord.source_order)
        .all()
    )


def get_owner_jobs(db: Session, owner_source_ids: list[int]):
    if not owner_source_ids:
        return []

    job_ids = (
        db.query(IntegrationJobSourceRecord.job_id)
        .filter(
            IntegrationJobSourceRecord.source_file_id.in_(
                owner_source_ids
            )
        )
        .distinct()
        .all()
    )

    ids = [item[0] for item in job_ids]

    if not ids:
        return []

    return (
        db.query(IntegrationJobRecord)
        .filter(IntegrationJobRecord.id.in_(ids))
        .order_by(IntegrationJobRecord.created_at.desc())
        .all()
    )


def get_result(db: Session, result_id: str):
    return db.get(IntegrationResultRecord, result_id)


def get_result_by_job(db: Session, job_id: str):
    return (
        db.query(IntegrationResultRecord)
        .filter(IntegrationResultRecord.job_id == job_id)
        .first()
    )


def get_lineage_by_result(db: Session, result_id: str):
    return (
        db.query(IntegrationLineageRecord)
        .filter(IntegrationLineageRecord.result_id == result_id)
        .order_by(IntegrationLineageRecord.created_at.asc())
        .all()
    )


def list_jobs(
    db: Session,
    source_file_id: int | None = None,
    status: str | None = None,
    limit: int = 50,
):
    query = db.query(IntegrationJobRecord)

    if source_file_id is not None:
        matching_job_ids = (
            db.query(IntegrationJobSourceRecord.job_id)
            .filter(
                IntegrationJobSourceRecord.source_file_id
                == source_file_id
            )
            .distinct()
            .subquery()
        )

        query = query.filter(
            IntegrationJobRecord.id.in_(matching_job_ids)
        )

    if status is not None:
        query = query.filter(
            IntegrationJobRecord.status == status
        )

    return (
        query
        .order_by(IntegrationJobRecord.created_at.desc())
        .limit(limit)
        .all()
    )
