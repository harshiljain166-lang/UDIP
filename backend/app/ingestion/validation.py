
from pathlib import Path
from uuid import uuid4


ALLOWED_EXTENSIONS = {
    ".csv",
    ".xlsx",
    ".json",
    ".txt",
    ".pdf",
}


def validate_filename(filename: str) -> str:
    if not filename or not filename.strip():
        raise ValueError("Filename is empty.")

    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file format: {extension}"
        )

    return extension


def validate_file_signature(extension: str, content: bytes):
    if not content:
        raise ValueError("Uploaded file is empty.")

    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF signature.")

    elif extension == ".xlsx":
        if not content.startswith(b"PK"):
            raise ValueError("Invalid Excel signature.")

    elif extension in {".txt", ".csv", ".json"}:
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError(
                "Text file must use UTF-8 encoding."
            )


def generate_storage_filename(extension: str) -> str:
    return f"{uuid4().hex}{extension}"
