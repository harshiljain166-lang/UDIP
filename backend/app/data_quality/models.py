from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class QualityIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issue_id: str = Field(default_factory=lambda: str(uuid4()))
    code: str
    title: str
    description: str
    severity: Literal["info", "warning", "error", "critical"]
    affected_columns: list[str] = Field(default_factory=list)
    affected_rows: int = Field(default=0, ge=0)
    sample_values: list[Any] = Field(default_factory=list)
    recommendation: str


class ColumnQualityProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    column_name: str
    detected_data_type: str = "unknown"
    total_rows: int = Field(default=0, ge=0)
    non_null_count: int = Field(default=0, ge=0)
    missing_count: int = Field(default=0, ge=0)
    missing_percentage: float = Field(default=0.0, ge=0, le=100)
    unique_count: int = Field(default=0, ge=0)
    uniqueness_percentage: float = Field(default=0.0, ge=0, le=100)
    minimum_value: str | None = None
    maximum_value: str | None = None
    mean: float | None = None
    median: float | None = None
    standard_deviation: float | None = None
    null_values_detected: bool = False
    constant_column: bool = False


class QualityMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_rows: int = Field(default=0, ge=0)
    total_columns: int = Field(default=0, ge=0)
    total_cells: int = Field(default=0, ge=0)
    missing_cells: int = Field(default=0, ge=0)
    duplicate_rows: int = Field(default=0, ge=0)
    completeness_percentage: float | None = Field(default=None, ge=0, le=100)
    uniqueness_percentage: float | None = Field(default=None, ge=0, le=100)
    validity_percentage: float | None = Field(default=None, ge=0, le=100)
    overall_score: float | None = Field(default=None, ge=0, le=100)


class DataQualityReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report_id: str = Field(default_factory=lambda: str(uuid4()))
    report_version: str = "1.0"
    source_file_id: int
    representation_id: str | None = None
    filename: str
    source_format: str
    status: Literal[
        "pending",
        "analyzing",
        "completed",
        "completed_with_warnings",
        "failed",
    ] = "pending"
    metrics: QualityMetrics = Field(default_factory=QualityMetrics)
    column_profiles: list[ColumnQualityProfile] = Field(default_factory=list)
    issues: list[QualityIssue] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    analysis_metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
