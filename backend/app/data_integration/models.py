from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


def utc_now():
    return datetime.now(timezone.utc)


class IntegrationSourceSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_file_id: int = Field(gt=0)
    alias: str | None = Field(default=None, max_length=255)
    table_name: str | None = Field(default=None, max_length=255)


class IntegrationJobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    owner_id: int = Field(gt=0)
    operation: Literal["join", "concatenate", "merge"]
    sources: list[IntegrationSourceSpec] = Field(
        min_length=2,
        max_length=50,
    )
    configuration: dict[str, Any] = Field(default_factory=dict)

    @field_validator("sources")
    @classmethod
    def validate_unique_sources(cls, sources):
        ids = [source.source_file_id for source in sources]

        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate source file IDs are not allowed.")

        return sources


class IntegrationColumn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    data_type: str
    nullable: bool = True


class IntegrationJobView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: str = Field(default_factory=lambda: str(uuid4()))
    operation: str
    status: Literal["queued", "running", "completed", "failed"]
    source_file_ids: list[int] = Field(default_factory=list)
    error_message: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class IntegrationResultView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    result_id: str = Field(default_factory=lambda: str(uuid4()))
    job_id: str
    artifact_format: str
    row_count: int = 0
    column_count: int = 0
    columns: list[IntegrationColumn] = Field(default_factory=list)
    source_file_ids: list[int] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)


class IntegrationLineageEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_file_id: int
    source_filename: str
    source_format: str
    input_row_count: int = 0
    output_row_count: int = 0
    transformation_details: dict[str, Any] = Field(default_factory=dict)
