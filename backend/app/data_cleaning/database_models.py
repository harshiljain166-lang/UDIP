from datetime import datetime, timezone

from sqlalchemy import (
    String, Integer, DateTime, ForeignKey, Text, JSON
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


def utc_now():
    return datetime.now(timezone.utc)


class CleaningJobRecord(Base):
    __tablename__ = "cleaning_jobs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, index=True
    )
    source_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("data_sources.id"),
        nullable=False, index=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    source_format: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="queued"
    )
    configuration: Mapped[dict] = mapped_column(JSON, nullable=False)
    operations: Mapped[list] = mapped_column(JSON, default=list)
    issues: Mapped[list] = mapped_column(JSON, default=list)
    result_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class CleaningResultRecord(Base):
    __tablename__ = "cleaning_results"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, index=True
    )
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cleaning_jobs.id"),
        nullable=False, index=True
    )
    source_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("data_sources.id"),
        nullable=False, index=True
    )
    result_data: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class CleaningLineageRecord(Base):
    __tablename__ = "cleaning_lineage"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, index=True
    )
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cleaning_jobs.id"),
        nullable=False, index=True
    )
    result_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cleaning_results.id"),
        nullable=False, index=True
    )
    lineage_data: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )
