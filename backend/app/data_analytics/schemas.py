from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


AnalyticsSection = Literal[
    "overview",
    "statistics",
    "missing_values",
    "distributions",
    "correlations",
    "categorical_analysis",
    "outlier_analysis",
    "insights",
]


class AnalyticsRequest(BaseModel):
    """Configuration for analyzing an uploaded dataset."""

    model_config = ConfigDict(extra="forbid")

    source_file_id: int = Field(gt=0)

    sections: list[AnalyticsSection] = Field(
        default_factory=lambda: [
            "overview",
            "statistics",
            "missing_values",
            "distributions",
            "correlations",
            "categorical_analysis",
            "outlier_analysis",
    "insights",
        ],
        min_length=1,
    )

    columns: list[str] | None = None

    correlation_method: Literal[
        "pearson",
        "spearman",
        "kendall",
    ] = "pearson"

    max_categories: int = Field(
        default=20,
        ge=2,
        le=100,
    )

    include_outlier_details: bool = True

    @field_validator("sections")
    @classmethod
    def validate_sections(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("Duplicate analytics sections are not allowed.")

        return value

    @field_validator("columns")
    @classmethod
    def validate_columns(cls, value):
        if value is None:
            return value

        if not value:
            raise ValueError("Columns cannot be an empty list.")

        normalized = [column.strip() for column in value]

        if any(not column for column in normalized):
            raise ValueError("Column names cannot be empty.")

        if len(normalized) != len(set(normalized)):
            raise ValueError("Duplicate column names are not allowed.")

        return normalized


class AnalyticsValidationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    valid: bool
    source_file_id: int
    selected_sections: list[str]
    selected_columns: list[str] | None = None
    warnings: list[str] = Field(default_factory=list)


class AnalyticsExecutionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    analysis_id: str
    source_file_id: int
    status: Literal["completed", "failed"]
    row_count: int = Field(ge=0)
    column_count: int = Field(ge=0)
    sections_completed: list[str] = Field(default_factory=list)
    results: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    error_message: str | None = None


class AnalyticsReportResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    analysis_id: str
    source_file_id: int
    generated_at: str
    report: dict[str, Any]
