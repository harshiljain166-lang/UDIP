import csv
import io
from collections import defaultdict
from pathlib import Path
from typing import Iterable

from app.security.authorization import mask_value
from app.security.classification import get_column_classifications


def get_masking_policies(db, source_ids: int | Iterable[int]):
    """
    Load column masking policies from one or more source datasets.

    If multiple sources define different strategies for the same
    column, redact is selected as the safest common strategy.
    """
    if isinstance(source_ids, int):
        source_ids = [source_ids]

    policies_by_column = defaultdict(set)

    for source_id in set(source_ids or []):
        if source_id is None:
            continue

        classifications = get_column_classifications(db, source_id)

        for item in classifications:
            strategy = item.masking_strategy or "redact"

            # "none" means the column must remain unchanged.
            if strategy == "none":
                continue

            policies_by_column[item.column_name].add(strategy)

    policies = {}

    for column, strategies in policies_by_column.items():
        policies[column] = {
            "masking_strategy": (
                next(iter(strategies))
                if len(strategies) == 1
                else "redact"
            )
        }

    return policies


def mask_record_list(records, policies):
    """Mask matching columns in a list of tabular records."""
    if not policies or not isinstance(records, list):
        return records

    output = []

    for record in records:
        if isinstance(record, dict):
            output.append(mask_record_dict(record, policies))
        else:
            output.append(record)

    return output


def mask_record_dict(record, policies):
    """Recursively mask matching keys while preserving other values."""
    output = {}

    for key, value in record.items():
        if key in policies:
            strategy = policies[key].get("masking_strategy", "redact")
            output[key] = mask_value(value, strategy)

        elif isinstance(value, dict):
            output[key] = mask_record_dict(value, policies)

        elif isinstance(value, list):
            output[key] = mask_record_list(value, policies)

        else:
            output[key] = value

    return output


def mask_nested_records(payload, policies):
    """
    Recursively process a payload.

    Only values whose dictionary keys match classified column names
    are masked. Other metadata and schema values remain unchanged.
    """
    if not policies:
        return payload

    if isinstance(payload, dict):
        return mask_record_dict(payload, policies)

    if isinstance(payload, list):
        return mask_record_list(payload, policies)

    return payload


def mask_representation_payload(payload, policies):
    """Mask only tabular preview records in a representation."""
    if not policies:
        return payload

    for table in payload.get("tables", []):
        if isinstance(table, dict):
            records = table.get("preview_records")
            if isinstance(records, list):
                table["preview_records"] = mask_record_list(
                    records, policies
                )

    return payload


def masked_csv_response(path: str | Path, policies: dict):
    """
    Read a CSV artifact and return a masked in-memory CSV response.

    The source artifact is never modified.
    """
    path = Path(path)

    with path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source)
        rows = list(reader)

    if not rows:
        content = ""
    else:
        headers = rows[0]
        masked_rows = [headers]

        for row in rows[1:]:
            updated = list(row)

            for index, column in enumerate(headers):
                if index >= len(updated):
                    continue

                policy = policies.get(column)

                if policy:
                    strategy = policy.get("masking_strategy", "redact")
                    updated[index] = mask_value(updated[index], strategy)

            masked_rows.append(updated)

        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerows(masked_rows)
        content = buffer.getvalue()

    from fastapi.responses import Response

    return Response(
        content=content.encode("utf-8-sig"),
        media_type="text/csv",
    )
