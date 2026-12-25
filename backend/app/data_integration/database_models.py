from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    String,
    Integer,
    DateTime,
    ForeignKey,
    Text,
    JSON,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


def utc_now():
    return datetime.now(timezone.utc)


def new_id():
    return str(uuid4())


class IntegrationJobRecord(Base):
    __tablename__ = "integration_jobs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    operation: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="queued"
    )
    configuration: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=dict
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class IntegrationJobSourceRecord(Base):
    __tablename__ = "integration_job_sources"

    __table_args__ = (
        UniqueConstraint(
            "job_id", "source_file_id",
            name="uq_integration_job_source"
        ),
        UniqueConstraint(
            "job_id", "source_order",
            name="uq_integration_source_order"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("integration_jobs.id"),
        nullable=False, index=True
    )
    source_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("data_sources.id"),
        nullable=False, index=True
    )
    source_order: Mapped[int] = mapped_column(Integer, nullable=False)
    source_alias: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )


class IntegrationResultRecord(Base):
    __tablename__ = "integration_results"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("integration_jobs.id"),
        nullable=False, index=True
    )
    artifact_path: Mapped[str] = mapped_column(Text, nullable=False)
    artifact_format: Mapped[str] = mapped_column(String(20), nullable=False)
    row_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    column_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    schema_data: Mapped[list] = mapped_column(
        JSON, nullable=False, default=list
    )
    result_details: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class IntegrationLineageRecord(Base):
    __tablename__ = "integration_lineage"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("integration_jobs.id"),
        nullable=False, index=True
    )
    result_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("integration_results.id"),
        nullable=False, index=True
    )
    source_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("data_sources.id"),
        nullable=False, index=True
    )
    source_filename: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    source_format: Mapped[str] = mapped_column(
        String(20), nullable=False
    )
    input_row_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    output_row_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    transformation_details: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )
