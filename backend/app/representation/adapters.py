from app.representation.models import (
    SourceMetadata,
    ColumnDefinition,
    TableRepresentation,
    DocumentRepresentation,
    QualitySummary,
    UniversalDataRepresentation,
)


def _normalize_columns(schema):
    columns = []

    for item in schema or []:
        if not isinstance(item, dict):
            continue

        name = item.get("column_name") or item.get("name")
        if not name:
            continue

        columns.append(
            ColumnDefinition(
                name=str(name),
                data_type=str(
                    item.get("data_type", item.get("dtype", "unknown"))
                ),
                nullable=bool(item.get("nullable", True)),
                missing_values=int(item.get("missing_values", 0) or 0),
                unique_values=item.get("unique_values"),
            )
        )

    return columns


def _make_table(name, data):
    metadata = data.get("metadata", {})
    if not isinstance(metadata, dict):
        metadata = {}

    schema = data.get("schema", [])
    preview = data.get("preview", [])

    row_count = metadata.get(
        "row_count",
        metadata.get(
            "record_count",
            data.get("row_count", data.get("record_count", 0)),
        ),
    )

    normalized_metadata = dict(metadata)

    # Preserve parser-specific structural information.
    for key in (
        "structure",
        "missing_values",
        "null_values",
        "statistical_summary",
    ):
        if key in data:
            normalized_metadata[key] = data[key]

    return TableRepresentation(
        name=name,
        columns=_normalize_columns(schema),
        row_count=int(row_count or 0),
        preview_records=[
            item for item in preview
            if isinstance(item, dict)
        ] if isinstance(preview, list) else [],
        metadata=normalized_metadata,
    )


def _extract_tables(file_format, interpretation):
    tables = []

    if file_format == "excel":
        sheets = interpretation.get("sheets", [])

        for index, sheet in enumerate(sheets):
            if not isinstance(sheet, dict):
                continue

            name = sheet.get("sheet_name", f"Sheet_{index + 1}")
            tables.append(_make_table(str(name), sheet))

    elif file_format in {"csv", "json"}:
        tables.append(_make_table("data", interpretation))

    return tables


def _make_document(file_format, interpretation):
    metadata = interpretation.get("metadata", {})

    if not isinstance(metadata, dict):
        metadata = {}

    if file_format == "pdf":
        pages = interpretation.get("pages", [])

        text = "\n".join(
            str(page.get("text_preview", ""))
            for page in pages
            if isinstance(page, dict)
        )

        return DocumentRepresentation(
            page_count=int(metadata.get("page_count", len(pages)) or 0),
            character_count=int(
                metadata.get(
                    "extracted_character_count",
                    len(text),
                ) or 0
            ),
            preview_text=text[:2000],
            metadata=metadata,
        )

    if file_format == "text":
        text = interpretation.get("preview", "")

        return DocumentRepresentation(
            character_count=int(
                metadata.get("character_count", len(text)) or 0
            ),
            preview_text=str(text)[:2000],
            metadata=metadata,
        )

    return None


def build_representation(
    file_id,
    original_filename,
    storage_filename,
    file_format,
    file_size_bytes,
    interpretation,
):
    if not isinstance(interpretation, dict):
        raise ValueError("Interpretation result must be a dictionary.")

    supported_formats = {"csv", "excel", "json", "text", "pdf"}

    if file_format not in supported_formats:
        raise ValueError(
            f"Unsupported representation format: {file_format}"
        )

    source = SourceMetadata(
        file_id=file_id,
        original_filename=original_filename,
        storage_filename=storage_filename,
        file_format=file_format,
        file_size_bytes=file_size_bytes,
    )

    tables = _extract_tables(file_format, interpretation)
    document = _make_document(file_format, interpretation)

    if tables and document:
        content_type = "mixed"
    elif tables:
        content_type = "tabular"
    else:
        content_type = "document"

    total_rows = sum(table.row_count for table in tables)

    total_columns = sum(
        len(table.columns) for table in tables
    )

    missing_values = sum(
        column.missing_values
        for table in tables
        for column in table.columns
    )

    duplicate_rows = sum(
        int(table.metadata.get("duplicate_rows", 0) or 0)
        for table in tables
    )

    total_cells = sum(
        table.row_count * len(table.columns)
        for table in tables
    )

    completeness = None

    if total_cells:
        completeness = round(
            max(0, total_cells - missing_values)
            / total_cells * 100,
            2,
        )

    quality = QualitySummary(
        total_rows=total_rows,
        total_columns=total_columns,
        missing_values=missing_values,
        duplicate_rows=duplicate_rows,
        completeness_percentage=completeness,
        quality_checks={
            "schema_available": bool(tables),
            "document_available": document is not None,
            "source_format_supported": True,
        },
    )

    return UniversalDataRepresentation(
        content_type=content_type,
        source=source,
        tables=tables,
        document=document,
        quality=quality,
        metadata={
            "source_interpretation_status": interpretation.get("status"),
            "adapter_version": "1.1",
        },
    )
