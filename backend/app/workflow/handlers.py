import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.core.storage_paths import resolve_stored_path
from app.models import DataSource
from app.interpretation.service import interpret_file
from app.representation.service import normalize_interpretation
from app.representation.repository import save_representation
from app.data_quality.file_service import load_tabular_dataframe
from app.data_quality.quality_scoring import generate_quality_report
from app.data_cleaning.database_models import CleaningJobRecord
from app.data_cleaning.execution_service import execute_cleaning_job
from app.data_cleaning.models import CleaningConfiguration
from app.data_integration.repository import create_job as create_integration_job
from app.data_integration.execution_service import execute_integration_job
from app.data_analytics.schemas import AnalyticsRequest
from app.data_analytics.execution_service import execute_analytics


class WorkflowHandlerError(RuntimeError):
    pass


def json_safe(value: Any):
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    elif hasattr(value, "to_dict"):
        value = value.to_dict()

    return json.loads(json.dumps(value, default=str))


def get_owner_id(task_input):
    owner_id = task_input.get("workflow_input", {}).get("owner_id")

    if not isinstance(owner_id, int) or isinstance(owner_id, bool):
        raise WorkflowHandlerError("Valid owner_id is required.")

    return owner_id


def get_owned_source(db, owner_id, source_file_id):
    if not isinstance(source_file_id, int) or isinstance(source_file_id, bool):
        raise WorkflowHandlerError("Invalid source_file_id.")

    source = db.get(DataSource, source_file_id)

    if source is None or source.owner_id != owner_id:
        raise WorkflowHandlerError("Source not found or access denied.")

    path = resolve_stored_path(source.file_path)

    if not path.is_file():
        raise WorkflowHandlerError("Source file is missing from storage.")

    return source


def get_source_id(task_input, configuration):
    source_id = configuration.get("source_file_id")

    if source_id is None:
        source_id = task_input.get("workflow_input", {}).get("source_file_id")

    if source_id is None:
        outputs = task_input.get("dependency_outputs", {})
        for output in outputs.values():
            if isinstance(output, dict) and output.get("source_file_id") is not None:
                source_id = output["source_file_id"]
                break

    if not isinstance(source_id, int) or isinstance(source_id, bool):
        raise WorkflowHandlerError("A valid source_file_id is required.")

    return source_id


def ingestion_handler(db, task_input, configuration):
    owner_id = get_owner_id(task_input)
    source = get_owned_source(
        db, owner_id, get_source_id(task_input, configuration)
    )

    return {
        "source_file_id": source.id,
        "filename": source.filename,
        "source_format": resolve_stored_path(source.file_path).suffix.lower().lstrip("."),
        "status": source.status,
        "validated": True,
    }


def interpretation_handler(db, task_input, configuration):
    owner_id = get_owner_id(task_input)
    source = get_owned_source(
        db, owner_id, get_source_id(task_input, configuration)
    )

    return {
        "source_file_id": source.id,
        "interpretation": json_safe(
            interpret_file(resolve_stored_path(source.file_path))
        ),
    }


def representation_handler(db, task_input, configuration):
    owner_id = get_owner_id(task_input)
    source = get_owned_source(
        db, owner_id, get_source_id(task_input, configuration)
    )

    file_path = resolve_stored_path(source.file_path)
    interpreted = interpret_file(file_path)

    if not isinstance(interpreted, dict):
        raise WorkflowHandlerError(
            "File interpretation returned an invalid result."
        )

    detection = interpreted.get("file_detection")
    interpretation = interpreted.get("interpretation")

    if not isinstance(detection, dict) or not isinstance(interpretation, dict):
        raise WorkflowHandlerError(
            "File interpretation is missing detection or interpretation data."
        )

    file_format = detection.get("format")
    if not isinstance(file_format, str) or not file_format:
        raise WorkflowHandlerError(
            "File format could not be determined."
        )

    representation = normalize_interpretation(
        file_id=source.id,
        original_filename=source.filename,
        storage_filename=file_path.name,
        file_format=file_format,
        file_size_bytes=file_path.stat().st_size,
        interpretation=interpretation,
    )

    representation_data = json_safe(representation)

    # Persist the representation using the existing artifact repository.
    save_representation(representation)

    tables = representation_data.get("tables") or []
    document = representation_data.get("document")
    quality = representation_data.get("quality") or {}

    return {
        "source_file_id": source.id,
        "representation_id": representation_data.get("representation_id"),
        "content_type": representation_data.get("content_type"),
        "artifact_saved": True,
        "table_count": len(tables),
        "tables": tables,
        "document": document,
        "quality": quality,
    }


def quality_handler(db, task_input, configuration):
    owner_id = get_owner_id(task_input)
    source = get_owned_source(
        db, owner_id, get_source_id(task_input, configuration)
    )

    dataframe = load_tabular_dataframe(str(resolve_stored_path(source.file_path)))

    report = generate_quality_report(
        dataframe,
        filename=source.filename,
        source_format=resolve_stored_path(source.file_path).suffix.lower().lstrip("."),
        source_file_id=source.id,
    )

    return {
        "source_file_id": source.id,
        "quality_report": json_safe(report),
    }


def cleaning_handler(db, task_input, configuration):
    owner_id = get_owner_id(task_input)
    source = get_owned_source(
        db, owner_id, get_source_id(task_input, configuration)
    )

    cleaning_options = configuration.get("cleaning_configuration", {})
    if not isinstance(cleaning_options, dict):
        raise WorkflowHandlerError("cleaning_configuration must be an object.")

    cleaning_configuration = CleaningConfiguration.model_validate(
        cleaning_options
    )

    job = CleaningJobRecord(
        id=str(uuid4()),
        source_file_id=source.id,
        filename=source.filename,
        source_format=resolve_stored_path(source.file_path).suffix.lower().lstrip("."),
        status="queued",
        configuration=cleaning_configuration.model_dump(mode="json"),
        operations=[],
        issues=[],
    )

    db.add(job)
    db.flush()

    result = execute_cleaning_job(db, job)
    db.refresh(job)

    return {
        "job_id": job.id,
        "source_file_id": source.id,
        "status": job.status,
        "result_id": job.result_id,
        "result": json_safe(result),
    }


def integration_handler(db, task_input, configuration):
    owner_id = get_owner_id(task_input)

    raw_sources = configuration.get("sources")
    if raw_sources is None:
        raw_sources = task_input.get("workflow_input", {}).get(
            "source_file_ids"
        )

    if not isinstance(raw_sources, list) or len(raw_sources) < 2:
        raise WorkflowHandlerError(
            "Integration requires at least two source files."
        )

    sources = []

    for index, item in enumerate(raw_sources):
        if isinstance(item, int) and not isinstance(item, bool):
            source_id = item
            alias = None
        elif isinstance(item, dict):
            source_id = item.get("source_file_id")
            alias = item.get("alias")
            if alias is not None and not isinstance(alias, str):
                raise WorkflowHandlerError("Source alias must be a string.")
        else:
            raise WorkflowHandlerError("Invalid integration source.")

        source = get_owned_source(db, owner_id, source_id)

        sources.append({
            "source_file_id": source.id,
            "source_order": index,
            "source_alias": alias or f"source_{index + 1}",
        })

    operation = configuration.get("operation")
    if operation not in {"join", "concatenate", "merge"}:
        raise WorkflowHandlerError(
            "Integration operation must be join, concatenate, or merge."
        )

    integration_configuration = configuration.get(
        "integration_configuration", {}
    )
    if not isinstance(integration_configuration, dict):
        raise WorkflowHandlerError(
            "integration_configuration must be an object."
        )

    job = create_integration_job(
        db=db,
        operation=operation,
        configuration=integration_configuration,
        sources=sources,
    )

    result = execute_integration_job(db, job)
    db.refresh(job)

    return {
        "job_id": job.id,
        "operation": job.operation,
        "status": job.status,
        "result_id": job.result_id,
        "result": json_safe(result),
        "source_file_ids": [
            item["source_file_id"] for item in sources
        ],
    }


def analytics_handler(db, task_input, configuration):
    owner_id = get_owner_id(task_input)
    source = get_owned_source(
        db, owner_id, get_source_id(task_input, configuration)
    )

    # Only analytics request fields are passed to the Pydantic schema.
    allowed_fields = {
        "sections",
        "columns",
        "correlation_method",
        "max_categories",
        "include_outlier_details",
    }
    request_data = {
        key: value
        for key, value in configuration.items()
        if key in allowed_fields
    }
    request_data["source_file_id"] = source.id

    try:
        request = AnalyticsRequest.model_validate(request_data)
    except Exception as exc:
        raise WorkflowHandlerError(
            f"Invalid analytics configuration: {exc}"
        ) from exc

    record = execute_analytics(
        db=db,
        source=source,
        owner_id=owner_id,
        request=request,
    )

    if record is None:
        raise WorkflowHandlerError(
            "Analytics execution did not return a report record."
        )

    if record.status != "completed":
        message = record.error_message or "Analytics execution failed."
        raise WorkflowHandlerError(
            f"Analytics report {record.id} failed: {message}"
        )

    return {
        "analysis_id": record.id,
        "source_file_id": source.id,
        "status": record.status,
        "report_data": json_safe(record.report_data or {}),
        "sections": (record.report_data or {}).get("sections", {}),
        "row_count": (record.report_data or {}).get(
            "dataset", {}
        ).get("rows"),
        "column_count": (record.report_data or {}).get(
            "dataset", {}
        ).get("columns"),
    }


def get_default_workflow_handlers():
    return {
        "ingestion": ingestion_handler,
        "interpretation": interpretation_handler,
        "representation": representation_handler,
        "quality": quality_handler,
        "cleaning": cleaning_handler,
        "integration": integration_handler,
        "analytics": analytics_handler,
    }
