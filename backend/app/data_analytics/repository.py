from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data_analytics.database_models import AnalyticsReportRecord


def create_analysis(
    db: Session,
    owner_id: int,
    source_file_id: int,
    filename: str,
    configuration: dict,
) -> AnalyticsReportRecord:

    record = AnalyticsReportRecord(
        id=str(uuid4()),
        owner_id=owner_id,
        source_file_id=source_file_id,
        filename=filename,
        status="running",
        configuration=configuration,
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    return record


def get_analysis(
    db: Session,
    analysis_id: str,
    owner_id: int,
):
    return db.scalar(
        select(AnalyticsReportRecord).where(
            AnalyticsReportRecord.id == analysis_id,
            AnalyticsReportRecord.owner_id == owner_id,
        )
    )


def list_analyses(
    db: Session,
    owner_id: int,
    limit: int = 50,
    offset: int = 0,
):
    statement = (
        select(AnalyticsReportRecord)
        .where(AnalyticsReportRecord.owner_id == owner_id)
        .order_by(AnalyticsReportRecord.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    return list(db.scalars(statement).all())


def complete_analysis(
    db: Session,
    record: AnalyticsReportRecord,
    report_data: dict,
):
    record.report_data = report_data
    record.status = "completed"
    record.error_message = None
    record.completed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(record)

    return record


def fail_analysis(
    db: Session,
    record: AnalyticsReportRecord,
    error_message: str,
):
    record.status = "failed"
    record.error_message = error_message[:4000]
    record.completed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(record)

    return record
