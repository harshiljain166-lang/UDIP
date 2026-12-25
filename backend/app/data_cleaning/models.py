from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class CleaningBaseModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
    )


class CleaningConfiguration(CleaningBaseModel):
    missing_value_strategy: Literal[
        "none", "drop_rows", "fill_mean",
        "fill_median", "fill_mode", "fill_constant"
    ] = "none"

    duplicate_strategy: Literal[
        "none", "drop_exact", "drop_by_columns"
    ] = "none"

    outlier_strategy: Literal[
        "none", "remove", "cap"
    ] = "none"

    fill_constant: Any = None

    selected_columns: list[str] = Field(default_factory=list)

    type_conversions: dict[str, str] = Field(default_factory=dict)

    trim_whitespace: bool = True

    case_normalization: Literal[
        "none", "lower", "upper", "title"
    ] = "none"

    standardize_strings: bool = False

    options: dict[str, Any] = Field(default_factory=dict)


class CleaningOperation(CleaningBaseModel):
    operation_id: UUID = Field(default_factory=uuid4)

    operation_type: Literal[
        "missing_value_treatment",
        "duplicate_handling",
        "type_conversion",
        "string_standardization",
        "outlier_treatment",
        "feature_engineering",
        "custom",
    ]

    status: Literal[
        "pending", "running", "completed", "failed", "skipped"
    ] = "pending"

    description: str

    affected_columns: list[str] = Field(default_factory=list)

    input_rows: int = Field(default=0, ge=0)

    output_rows: int = Field(default=0, ge=0)

    affected_rows: int = Field(default=0, ge=0)

    configuration: dict[str, Any] = Field(default_factory=dict)

    metadata: dict[str, Any] = Field(default_factory=dict)

    error_message: str | None = None

    started_at: datetime | None = None

    completed_at: datetime | None = None


class CleaningIssue(CleaningBaseModel):
    issue_id: UUID = Field(default_factory=uuid4)

    code: str

    title: str

    description: str

    severity: Literal[
        "info", "warning", "error", "critical"
    ] = "warning"

    affected_columns: list[str] = Field(default_factory=list)

    affected_rows: int = Field(default=0, ge=0)

    sample_values: list[Any] = Field(default_factory=list)

    recommendation: str | None = None


class CleaningResult(CleaningBaseModel):
    result_id: UUID = Field(default_factory=uuid4)

    job_id: UUID

    source_file_id: int = Field(ge=1)

    source_representation_id: str | None = None

    filename: str

    source_format: str

    status: Literal[
        "completed", "completed_with_warnings", "failed"
    ]

    input_rows: int = Field(ge=0)

    output_rows: int = Field(ge=0)

    input_columns: int = Field(ge=0)

    output_columns: int = Field(ge=0)

    artifact_format: str | None = None

    artifact_path: str | None = None

    output_sha256: str | None = None

    operations: list[CleaningOperation] = Field(default_factory=list)

    issues: list[CleaningIssue] = Field(default_factory=list)

    summary: dict[str, Any] = Field(default_factory=dict)

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class CleaningLineage(CleaningBaseModel):
    lineage_id: UUID = Field(default_factory=uuid4)

    job_id: UUID

    result_id: UUID

    source_file_id: int = Field(ge=1)

    source_representation_id: str | None = None

    original_filename: str

    source_format: str

    parent_version: str = "original"

    output_version: str

    operation_ids: list[UUID] = Field(default_factory=list)

    artifact_path: str | None = None

    metadata: dict[str, Any] = Field(default_factory=dict)

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class CleaningJob(CleaningBaseModel):
    job_id: UUID = Field(default_factory=uuid4)

    source_file_id: int = Field(ge=1)

    source_representation_id: str | None = None

    filename: str

    source_format: str

    status: Literal[
        "queued",
        "running",
        "completed",
        "completed_with_warnings",
        "failed",
        "cancelled",
    ] = "queued"

    configuration: CleaningConfiguration = Field(
        default_factory=CleaningConfiguration
    )

    operations: list[CleaningOperation] = Field(default_factory=list)

    issues: list[CleaningIssue] = Field(default_factory=list)

    result: CleaningResult | None = None

    error_message: str | None = None

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    started_at: datetime | None = None

    completed_at: datetime | None = None
