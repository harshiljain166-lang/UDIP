
from pathlib import Path
import zipfile

from app.ingestion.validation import ALLOWED_EXTENSIONS


SUPPORTED_FORMATS = {
    ".csv": "csv",
    ".xlsx": "excel",
    ".json": "json",
    ".txt": "text",
    ".pdf": "pdf",
}


def detect_file_format(file_path: str | Path) -> dict:
    """
    Identify a supported file using its extension
    and basic file-signature checks.
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    if not path.is_file():
        raise ValueError("The supplied path is not a file.")

    extension = path.suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file extension: {extension}")

    detected_format = SUPPORTED_FORMATS[extension]

    with path.open("rb") as file:
        header = file.read(8192)

    if not header:
        raise ValueError("The file is empty.")

    # PDF signature validation
    if extension == ".pdf":
        if not header.startswith(b"%PDF-"):
            raise ValueError("File extension and PDF signature do not match.")

    # Excel XLSX validation
    elif extension == ".xlsx":
        if not zipfile.is_zipfile(path):
            raise ValueError("Invalid XLSX file: ZIP structure not found.")

        with zipfile.ZipFile(path, "r") as archive:
            required_files = {
                "[Content_Types].xml",
                "xl/workbook.xml",
            }

            available_files = set(archive.namelist())

            if not required_files.issubset(available_files):
                raise ValueError("Invalid Excel workbook structure.")

    # Text-based file validation
    elif extension in {".csv", ".json", ".txt"}:
        try:
            header.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(
                "Text-based files must use UTF-8 encoding."
            ) from error

    return {
        "filename": path.name,
        "extension": extension,
        "format": detected_format,
        "file_size_bytes": path.stat().st_size,
        "signature_valid": True,
        "status": "recognized",
    }
