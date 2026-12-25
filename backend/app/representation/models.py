from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class SourceMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file_id: int | None = None
    original_filename: str
    storage_filename: str
    file_format: str
    file_size_bytes: int


class ColumnDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    data_type: str
    nullable: bool = True
    missing_values: int = 0
    unique_values: int | None = None


class TableRepresentation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    columns: list[ColumnDefinition] = Field(default_factory=list)
    row_count: int = 0
    data_ref: str | None = None
    preview_records: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DocumentRepresentation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content_ref: str | None = None
    page_count: int = 0
    character_count: int = 0
    preview_text: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class QualitySummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_rows: int = 0
    total_columns: int = 0
    missing_values: int = 0
    duplicate_rows: int = 0
    completeness_percentage: float | None = None
    quality_checks: dict[str, Any] = Field(default_factory=dict)


class UniversalDataRepresentation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    representation_id: str = Field(
        default_factory=lambda: str(uuid4())
    )
    representation_version: str = "1.0"

    content_type: Literal["tabular", "document", "mixed"]

    source: SourceMetadata

    tables: list[TableRepresentation] = Field(default_factory=list)
    document: DocumentRepresentation | None = None

    quality: QualitySummary = Field(default_factory=QualitySummary)

    metadata: dict[str, Any] = Field(default_factory=dict)

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
