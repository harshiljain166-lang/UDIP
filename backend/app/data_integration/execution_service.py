
import hashlib
import json
import math
import os

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd

from app.models import DataSource
from app.data_quality.file_service import load_tabular_dataframe

from app.data_integration.database_models import (
    IntegrationJobRecord,
    IntegrationResultRecord,
    IntegrationLineageRecord,
)
from app.data_integration.repository import (
    get_job,
    get_job_sources,
)
from app.data_integration.pipeline import execute_integration_pipeline
from app.core.storage_paths import resolve_stored_path, get_storage_directory


BACKEND_DIR = Path(__file__).resolve().parents[2]
OUTPUT_DIR = get_storage_directory("integrated_outputs")

SUPPORTED_FORMATS = {".csv", ".xlsx", ".json"}


def utc_now():
    return datetime.now(timezone.utc)


def json_safe(value):
    """Convert nested values into JSON-compatible Python values."""

    if isinstance(value, dict):
        return {
            str(key): json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]

    if hasattr(value, "item"):
        try:
            return json_safe(value.item())
        except (ValueError, TypeError):
            pass

    if isinstance(value, float) and not math.isfinite(value):
        return None

    if isinstance(value, (datetime, pd.Timestamp)):
        return value.isoformat()

    if value is None or isinstance(value, (str, int, float, bool)):
        return value

    return str(value)


def save_integrated_dataframe(dataframe):
    """Save the final dataset atomically and return its path and hash."""

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid4().hex}_integrated.csv"
    output_path = OUTPUT_DIR / filename
    temporary_path = OUTPUT_DIR / f"{filename}.tmp"

    try:
        dataframe.to_csv(
            temporary_path,
            index=False,
            encoding="utf-8-sig",
        )

        os.replace(temporary_path, output_path)

        digest = hashlib.sha256()

        with output_path.open("rb") as file:
            for chunk in iter(
                lambda: file.read(1024 * 1024),
                b"",
            ):
                digest.update(chunk)

        return str(output_path.resolve()), digest.hexdigest()

    except Exception:
        if temporary_path.exists():
            temporary_path.unlink()

        if output_path.exists():
            output_path.unlink()

        raise


def load_integration_datasets(db, job_record):
    """Load only the sources registered against this integration job."""

    source_records = get_job_sources(db, job_record.id)

    if len(source_records) < 2:
        raise ValueError(
            "An integration job requires at least two registered sources."
        )

    datasets = {}
    source_metadata = []

    for index, registered_source in enumerate(
        source_records,
        start=1,
    ):
        source = db.get(
            DataSource,
            registered_source.source_file_id,
        )

        if source is None:
            raise FileNotFoundError(
                f"Source record {registered_source.source_file_id} "
                "was not found."
            )

        if source.status != "uploaded":
            raise ValueError(
                f"Source '{source.filename}' is not in uploaded status."
            )

        source_path = resolve_stored_path(source.file_path)

        if not source_path.exists() or not source_path.is_file():
            raise FileNotFoundError(
                f"Source file '{source.filename}' is missing from storage."
            )

        extension = source_path.suffix.lower()

        if extension not in SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported integration format for "
                f"'{source.filename}'. Supported formats: "
                "CSV, XLSX and JSON."
            )

        alias = (
            registered_source.source_alias
            or f"source_{index}"
        )

        alias = alias.strip()

        if not alias:
            alias = f"source_{index}"

        if alias in datasets:
            raise ValueError(
                f"Duplicate dataset alias '{alias}'. "
                "Each source must have a unique alias."
            )

        dataframe = load_tabular_dataframe(source_path)

        datasets[alias] = dataframe

        source_metadata.append({
            "source_file_id": source.id,
            "filename": source.filename,
            "format": extension.lstrip("."),
            "alias": alias,
            "input_rows": len(dataframe),
            "input_columns": len(dataframe.columns),
        })

    return datasets, source_metadata


def execute_integration_job(db, job_record):
    """
    Execute a registered integration job.

    The pipeline configuration must contain:
        {
            "stages": [...],
            "final_dataset": "output_name"
        }
    """

    artifact_path = None

    try:
        current_job = get_job(db, job_record.id)

        if current_job is None:
            raise LookupError("Integration job was not found.")

        if current_job.status != "queued":
            raise ValueError(
                f"Cannot execute job with status '{current_job.status}'."
            )

        current_job.status = "running"
        current_job.started_at = utc_now()
        current_job.error_message = None

        db.commit()

        datasets, source_metadata = load_integration_datasets(
            db,
            current_job,
        )

        configuration = current_job.configuration or {}

        stages = configuration.get("stages")
        final_dataset = configuration.get("final_dataset")

        if not isinstance(stages, list) or not stages:
            raise ValueError(
                "Integration configuration must contain a non-empty "
                "'stages' list."
            )

        if final_dataset is not None and (
            not isinstance(final_dataset, str)
            or not final_dataset.strip()
        ):
            raise ValueError(
                "'final_dataset' must be a non-empty string."
            )

        pipeline_result = execute_integration_pipeline(
            datasets=datasets,
            stages=stages,
            final_dataset=final_dataset,
        )

        if pipeline_result.get("status") != "completed":
            report = json_safe(
                pipeline_result.get("execution_report", {})
            )

            raise RuntimeError(
                "Integration pipeline failed: "
                + json.dumps(report, ensure_ascii=False)
            )

        final_dataframe = pipeline_result.get("dataframe")

        if not isinstance(final_dataframe, pd.DataFrame):
            raise RuntimeError(
                "Integration pipeline did not return a valid DataFrame."
            )

        artifact_path, output_hash = save_integrated_dataframe(
            final_dataframe
        )

        result_id = str(uuid4())

        schema_data = [
            {
                "name": str(column),
                "data_type": str(final_dataframe[column].dtype),
                "nullable": bool(final_dataframe[column].isna().any()),
            }
            for column in final_dataframe.columns
        ]

        result_details = json_safe({
            "operation": current_job.operation,
            "final_dataset_name": pipeline_result.get(
                "final_dataset_name"
            ),
            "source_metadata": source_metadata,
            "execution_report": pipeline_result.get(
                "execution_report", {}
            ),
            "analysis_reports": pipeline_result.get("reports", {}),
            "output_sha256": output_hash,
        })

        result_record = IntegrationResultRecord(
            id=result_id,
            job_id=current_job.id,
            artifact_path=artifact_path,
            artifact_format="csv",
            row_count=len(final_dataframe),
            column_count=len(final_dataframe.columns),
            schema_data=schema_data,
            result_details=result_details,
        )

        db.add(result_record)
        db.flush()

        for metadata in source_metadata:
            lineage_record = IntegrationLineageRecord(
                job_id=current_job.id,
                result_id=result_id,
                source_file_id=metadata["source_file_id"],
                source_filename=metadata["filename"],
                source_format=metadata["format"],
                input_row_count=metadata["input_rows"],
                output_row_count=len(final_dataframe),
                transformation_details=json_safe({
                    "source_alias": metadata["alias"],
                    "final_dataset": pipeline_result.get(
                        "final_dataset_name"
                    ),
                    "execution_report": pipeline_result.get(
                        "execution_report", {}
                    ),
                    "output_sha256": output_hash,
                }),
            )

            db.add(lineage_record)

        current_job.result_id = result_id
        current_job.status = "completed"
        current_job.completed_at = utc_now()
        current_job.error_message = None

        db.commit()
        db.refresh(result_record)

        return result_record

    except Exception as exc:
        db.rollback()

        if artifact_path:
            try:
                saved_path = Path(artifact_path).resolve()
                output_root = OUTPUT_DIR.resolve()
                saved_path.relative_to(output_root)

                if saved_path.is_file():
                    saved_path.unlink()
            except (ValueError, OSError):
                pass

        failed_job = get_job(db, job_record.id)

        if failed_job is not None:
            failed_job.status = "failed"
            failed_job.error_message = (
                f"{type(exc).__name__}: {exc}"
            )
            failed_job.completed_at = utc_now()

            db.commit()

        raise
