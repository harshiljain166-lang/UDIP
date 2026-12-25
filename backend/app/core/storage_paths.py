from pathlib import Path, PureWindowsPath

from app.core.config import settings

BACKEND_DIR = Path(__file__).resolve().parents[2]

STORAGE_DIRECTORIES = {
    "uploads",
    "cleaned_outputs",
    "integrated_outputs",
    "quality_reports",
    "representations",
}


def get_storage_root() -> Path:
    configured_root = settings.UDIP_STORAGE_ROOT.strip()

    if configured_root:
        root = Path(configured_root).expanduser()
        if not root.is_absolute():
            root = BACKEND_DIR / root
        return root

    return BACKEND_DIR / "storage"


def get_storage_directory(name: str) -> Path:
    if name not in STORAGE_DIRECTORIES:
        raise ValueError(f"Unsupported storage directory: {name}")

    return get_storage_root() / name


def resolve_upload_directory(local_storage_path: str) -> Path:
    if settings.UDIP_STORAGE_ROOT.strip():
        directory = get_storage_directory("uploads")
    else:
        directory = Path(local_storage_path).expanduser()

        if not directory.is_absolute():
            directory = BACKEND_DIR / directory

    directory.mkdir(parents=True, exist_ok=True)
    return directory


def resolve_stored_path(value: str | Path) -> Path:
    original = Path(value).expanduser()

    if original.exists():
        return original

    raw_value = str(value).strip()
    windows_parts = list(PureWindowsPath(raw_value).parts)
    normalized_parts = [part.lower() for part in windows_parts]

    for index, part in enumerate(normalized_parts):
        if part == "storage" and index + 1 < len(windows_parts):
            directory_name = normalized_parts[index + 1]

            if directory_name not in STORAGE_DIRECTORIES:
                continue

            remaining_parts = windows_parts[index + 2:]

            if any(part in {".", ".."} for part in remaining_parts):
                raise ValueError("Unsafe storage path")

            return get_storage_directory(directory_name).joinpath(
                *remaining_parts
            )

    normalized = raw_value.replace("\\", "/").lstrip("/")
    parts = Path(normalized).parts

    if len(parts) >= 2 and parts[0] in STORAGE_DIRECTORIES:
        if any(part in {".", ".."} for part in parts[1:]):
            raise ValueError("Unsafe storage path")

        return get_storage_root().joinpath(*parts)

    return original
