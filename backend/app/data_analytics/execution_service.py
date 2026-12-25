from pathlib import Path
from app.core.storage_paths import resolve_stored_path, get_storage_directory

from sqlalchemy.orm import Session

from app.data_quality.file_service import load_tabular_dataframe
from app.data_analytics.report_engine import generate_analytics_report
from app.data_analytics import repository


class AnalyticsExecutionError(Exception):
    pass


def execute_analytics(
    db: Session,
    source,
    owner_id: int,
    request,
):
    configuration = request.model_dump(mode="json")

    record = repository.create_analysis(
        db=db,
        owner_id=owner_id,
        source_file_id=source.id,
        filename=source.filename,
        configuration=configuration,
    )

    try:
        source_path = resolve_stored_path(source.file_path)

        if not source_path.exists() or not source_path.is_file():
            raise FileNotFoundError("Source file does not exist in storage.")

        dataframe = load_tabular_dataframe(str(source_path))

        if request.columns:
            missing_columns = [
                column for column in request.columns
                if column not in dataframe.columns
            ]

            if missing_columns:
                raise ValueError(
                    f"Unknown requested columns: {missing_columns}"
                )

        report = generate_analytics_report(
            dataframe,
            request=request,
            source_file_id=source.id,
        )

        repository.complete_analysis(
            db=db,
            record=record,
            report_data=report,
        )

    except Exception as exc:
        db.rollback()

        record = repository.get_analysis(
            db=db,
            analysis_id=record.id,
            owner_id=owner_id,
        )

        if record is not None:
            repository.fail_analysis(
                db=db,
                record=record,
                error_message=f"{type(exc).__name__}: {exc}",
            )

    return record
