from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Integer,
    DateTime,
    ForeignKey,
    Text,
    JSON,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


def utc_now():
    return datetime.now(timezone.utc)


class AnalyticsReportRecord(Base):
    __tablename__ = "analytics_reports"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, index=True
    )

    owner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"),
        nullable=False, index=True
    )

    source_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("data_sources.id"),
        nullable=False, index=True
    )

    filename: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="running"
    )

    configuration: Mapped[dict] = mapped_column(
        JSON, nullable=False
    )

    report_data: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )

    error_message: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
