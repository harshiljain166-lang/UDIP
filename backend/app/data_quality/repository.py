import json
import os
from pathlib import Path
from uuid import UUID

from app.data_quality.models import DataQualityReport
from app.core.storage_paths import get_storage_directory


BACKEND_DIR = Path(__file__).resolve().parents[2]
REPORT_DIR = get_storage_directory("quality_reports")


def _report_path(report_id: str) -> Path:
    try:
        safe_id = str(UUID(report_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid quality report ID.")

    return REPORT_DIR / f"{safe_id}.json"


def save_quality_report(report: DataQualityReport) -> str:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    report_id = str(report.report_id)
    destination = _report_path(report_id)
    temporary = destination.with_suffix(".tmp")

    try:
        content = json.dumps(
            report.model_dump(mode="json"),
            ensure_ascii=False,
            indent=2,
        )

        with open(temporary, "w", encoding="utf-8") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())

        os.replace(temporary, destination)

    except Exception:
        if temporary.exists():
            temporary.unlink()
        raise

    return report_id


def load_quality_report(report_id: str) -> DataQualityReport:
    path = _report_path(report_id)

    if not path.exists():
        raise FileNotFoundError("Quality report not found.")

    with open(path, "r", encoding="utf-8") as file:
        content = json.load(file)

    return DataQualityReport.model_validate(content)
