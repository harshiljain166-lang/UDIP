from app.representation.adapters import build_representation


def normalize_interpretation(
    file_id: int,
    original_filename: str,
    storage_filename: str,
    file_format: str,
    file_size_bytes: int,
    interpretation: dict,
):
    return build_representation(
        file_id=file_id,
        original_filename=original_filename,
        storage_filename=storage_filename,
        file_format=file_format,
        file_size_bytes=file_size_bytes,
        interpretation=interpretation,
    )
