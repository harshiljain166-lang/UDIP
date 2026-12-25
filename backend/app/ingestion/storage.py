
import hashlib
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.storage_paths import resolve_upload_directory
from app.ingestion.validation import (
    validate_filename,
    validate_file_signature,
    generate_storage_filename
)


BACKEND_DIR = Path(__file__).resolve().parents[2]


def get_upload_directory() -> Path:
    return resolve_upload_directory(settings.LOCAL_STORAGE_PATH)


async def save_uploaded_file(
    upload_file: UploadFile
) -> dict:

    original_filename = upload_file.filename or ""

    extension = validate_filename(original_filename)

    storage_filename = generate_storage_filename(extension)

    directory = get_upload_directory()
    file_path = directory / storage_filename

    total_size = 0
    checksum = hashlib.sha256()
    first_chunk = True

    max_size = settings.MAX_UPLOAD_SIZE_BYTES
    chunk_size = settings.UPLOAD_CHUNK_SIZE_BYTES

    try:
        with file_path.open("xb") as destination:

            while True:
                chunk = await upload_file.read(chunk_size)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > max_size:
                    raise ValueError(
                        "File exceeds the maximum upload limit of 2 GB."
                    )

                if first_chunk:
                    validate_file_signature(extension, chunk)
                    first_chunk = False

                checksum.update(chunk)
                destination.write(chunk)

        if total_size == 0:
            raise ValueError("Uploaded file is empty.")

        return {
            "original_filename": original_filename,
            "storage_filename": storage_filename,
            "file_path": str(file_path.resolve()),
            "extension": extension,
            "file_size": total_size,
            "sha256": checksum.hexdigest()
        }

    except Exception:
        if file_path.exists():
            file_path.unlink()

        raise

    finally:
        await upload_file.close()
