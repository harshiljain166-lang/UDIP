import json
import os
from pathlib import Path
from uuid import UUID

from app.representation.models import UniversalDataRepresentation
from app.core.storage_paths import get_storage_directory


BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_STORAGE_DIR = get_storage_directory("representations")


def _artifact_path(
    representation_id: str,
    storage_dir: str | Path | None = None,
) -> Path:
    try:
        safe_id = str(UUID(representation_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid representation ID.")

    base_dir = Path(storage_dir) if storage_dir else DEFAULT_STORAGE_DIR
    return base_dir / f"{safe_id}.json"


def save_representation(
    representation: UniversalDataRepresentation,
    storage_dir: str | Path | None = None,
) -> str:
    artifact_path = _artifact_path(
        representation.representation_id,
        storage_dir,
    )

    artifact_path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = artifact_path.with_suffix(".tmp")

    try:
        payload = representation.model_dump(mode="json")

        with temporary_path.open("w", encoding="utf-8") as file:
            json.dump(
                payload,
                file,
                ensure_ascii=False,
                indent=2,
            )
            file.flush()
            os.fsync(file.fileno())

        temporary_path.replace(artifact_path)

    except Exception:
        if temporary_path.exists():
            temporary_path.unlink()
        raise

    return str(artifact_path)


def load_representation(
    representation_id: str,
    storage_dir: str | Path | None = None,
) -> UniversalDataRepresentation:
    artifact_path = _artifact_path(
        representation_id,
        storage_dir,
    )

    if not artifact_path.exists():
        raise FileNotFoundError("Representation artifact not found.")

    with artifact_path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    return UniversalDataRepresentation.model_validate(payload)
