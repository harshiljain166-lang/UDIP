import hashlib
import json
import os

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.data_cleaning.models import (
    CleaningConfiguration,
    CleaningOperation,
    CleaningIssue,
    CleaningJob,
    CleaningResult,
    CleaningLineage,
)
from app.data_cleaning.pipeline_service import run_cleaning_pipeline
from app.data_quality.file_service import load_tabular_dataframe
from app.data_cleaning import repository
from app.core.storage_paths import get_storage_directory, resolve_stored_path


BACKEND_DIR = Path(__file__).resolve().parents[2]
OUTPUT_DIR = get_storage_directory("cleaned_outputs")

STAGE_TYPES = {
    "missing_values": "missing_value_treatment",
    "duplicates": "duplicate_handling",
    "type_conversion": "type_conversion",
    "text_standardization": "string_standardization",
    "outliers": "outlier_treatment",
    "transformations": "feature_engineering",
}


def utc_now():
    return datetime.now(timezone.utc)


def json_safe(value):
    return json.loads(json.dumps(value, default=str))


def normalize_operations(raw_operations):
    operations = []

    for item in raw_operations:
        stage = item.get("stage", "custom")
        status = item.get("status", "completed")

        if status not in {
            "pending", "running", "completed", "failed", "skipped"
        }:
            status = "completed"

        details = item.get("details", [])

        operations.append(
            CleaningOperation(
                operation_type=STAGE_TYPES.get(stage, "custom"),
                status=status,
                description=f"Cleaning pipeline stage: {stage}",
                input_rows=max(0, int(item.get("input_rows", 0))),
                output_rows=max(0, int(item.get("output_rows", 0))),
                affected_rows=abs(
                    int(item.get("input_rows", 0))
                    - int(item.get("output_rows", 0))
                ),
                configuration={},
                metadata=json_safe({
                    "stage": stage,
                    "details": details,
                    "error": item.get("error"),
                }),
                error_message=item.get("error"),
            )
        )

    return operations


def normalize_issues(raw_issues):
    issues = []

    for item in raw_issues:
        if not isinstance(item, dict):
            continue

        severity = item.get("severity", "warning")
        if severity not in {"info", "warning", "error", "critical"}:
            severity = "warning"

        issues.append(
            CleaningIssue(
                code=str(item.get("code", "CLEANING_ISSUE")),
                title=str(item.get("title", "Cleaning issue")),
                description=str(
                    item.get("description", item.get("message", ""))
                ),
                severity=severity,
                affected_columns=item.get(
                    "affected_columns", item.get("columns", [])
                ) or [],
                affected_rows=max(0, int(item.get("affected_rows", 0))),
                sample_values=json_safe(
                    item.get("sample_values", []) or []
                ),
                recommendation=item.get("recommendation"),
            )
        )

    return issues


def save_cleaned_dataframe(dataframe, filename):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_name = f"{uuid4().hex}_cleaned.csv"
    output_path = OUTPUT_DIR / output_name
    temporary_path = OUTPUT_DIR / f"{output_name}.tmp"

    try:
        dataframe.to_csv(
            temporary_path,
            index=False,
            encoding="utf-8-sig",
        )

        os.replace(temporary_path, output_path)

        digest = hashlib.sha256()
        with output_path.open("rb") as file:
            for chunk in iter(lambda: file.read(1024 * 1024), b""):
                digest.update(chunk)

        return str(output_path.resolve()), digest.hexdigest()

    except Exception:
        if temporary_path.exists():
            temporary_path.unlink()
        if output_path.exists():
            output_path.unlink()
        raise


def execute_cleaning_job(db, job_record):
    source = None

    try:
        source = db.get(
            __import__(
                "app.models", fromlist=["DataSource"]
            ).DataSource,
            job_record.source_file_id,
        )

        if source is None:
            raise FileNotFoundError("Source file record not found.")

        source_path = resolve_stored_path(source.file_path)

        if not source_path.exists() or not source_path.is_file():
            raise FileNotFoundError("Source file is missing from storage.")

        configuration = CleaningConfiguration.model_validate(
            job_record.configuration
        )

        job_record.status = "running"
        job_record.started_at = utc_now()
        job_record.error_message = None
        repository.update_job(db, job_record)

        dataframe = load_tabular_dataframe(source_path)

        pipeline_result = run_cleaning_pipeline(
            dataframe=dataframe,
            configuration=configuration,
            stop_on_error=True,
        )

        job_record.operations = json_safe(
            pipeline_result.get("operations", [])
        )
        job_record.issues = json_safe(
            pipeline_result.get("issues", [])
        )

        if not pipeline_result.get("success", False):
            errors = pipeline_result.get("errors", [])
            job_record.status = "failed"
            job_record.error_message = json.dumps(
                json_safe(errors), ensure_ascii=False
            )
            job_record.completed_at = utc_now()
            repository.update_job(db, job_record)
            raise RuntimeError("Cleaning pipeline execution failed.")

        cleaned = pipeline_result["dataframe"]

        artifact_path, output_hash = save_cleaned_dataframe(
            cleaned, source.filename
        )

        operations = normalize_operations(
            pipeline_result.get("operations", [])
        )
        issues = normalize_issues(
            pipeline_result.get("issues", [])
        )

        result_id = uuid4()
        result_status = (
            "completed_with_warnings" if issues else "completed"
        )

        summary = json_safe(pipeline_result.get("summary", {}))
        summary["source_file_id"] = source.id
        summary["output_sha256"] = output_hash

        result = CleaningResult(
            result_id=result_id,
            job_id=__import__("uuid").UUID(job_record.id),
            source_file_id=source.id,
            filename=source.filename,
            source_format=source_path.suffix.lower().lstrip("."),
            status=result_status,
            input_rows=len(dataframe),
            output_rows=len(cleaned),
            input_columns=len(dataframe.columns),
            output_columns=len(cleaned.columns),
            artifact_format="csv",
            artifact_path=artifact_path,
            output_sha256=output_hash,
            operations=operations,
            issues=issues,
            summary=summary,
        )

        repository.create_result(db, result)

        lineage = CleaningLineage(
            job_id=result.job_id,
            result_id=result.result_id,
            source_file_id=source.id,
            original_filename=source.filename,
            source_format=result.source_format,
            parent_version="original",
            output_version=f"cleaned-{str(result_id)[:8]}",
            operation_ids=[
                operation.operation_id for operation in operations
            ],
            artifact_path=artifact_path,
            metadata={
                "output_sha256": output_hash,
                "input_rows": len(dataframe),
                "output_rows": len(cleaned),
                "pipeline_summary": summary,
            },
        )

        repository.create_lineage(db, lineage)

        job_record.status = result_status
        job_record.result_id = str(result.result_id)
        job_record.operations = [
            operation.model_dump(mode="json")
            for operation in operations
        ]
        job_record.issues = [
            issue.model_dump(mode="json") for issue in issues
        ]
        job_record.completed_at = utc_now()
        repository.update_job(db, job_record)

        return result

    except Exception as exc:
        db.rollback()

        record = repository.get_job(db, job_record.id)
        if record is not None and record.status != "failed":
            record.status = "failed"
            record.error_message = str(exc)
            record.completed_at = utc_now()
            repository.update_job(db, record)

        raise
