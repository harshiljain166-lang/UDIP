from typing import Any

import pandas as pd

from app.data_integration.entity_resolution import normalize_entity_value


SUPPORTED_STRATEGIES = {
    "source_priority",
    "latest_wins",
    "most_complete",
    "manual",
}


def _validate_dataframe(dataframe, entity_keys, fields):
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("dataframe must be a pandas DataFrame.")

    if dataframe.columns.duplicated().any():
        raise ValueError("DataFrame contains duplicate column names.")

    if not isinstance(entity_keys, (list, tuple)) or not entity_keys:
        raise ValueError("At least one entity key is required.")

    if not isinstance(fields, (list, tuple)) or not fields:
        raise ValueError("At least one field is required.")

    if not all(
        isinstance(column, str) and column.strip()
        for column in list(entity_keys) + list(fields)
    ):
        raise ValueError("Column names must be non-empty strings.")

    if len(entity_keys) != len(set(entity_keys)):
        raise ValueError("Duplicate entity keys are not allowed.")

    if len(fields) != len(set(fields)):
        raise ValueError("Duplicate fields are not allowed.")

    overlap = set(entity_keys) & set(fields)
    if overlap:
        raise ValueError(
            f"Entity keys cannot also be resolution fields: {sorted(overlap)}"
        )

    required = list(entity_keys) + list(fields)
    missing = [column for column in required if column not in dataframe.columns]

    if missing:
        raise ValueError(f"Missing required columns: {missing}")


def _is_missing(value):
    if value is None:
        return True

    try:
        result = pd.isna(value)
        return bool(result)
    except (TypeError, ValueError):
        return False


def _entity_groups(dataframe, entity_keys):
    """
    Return entity groups using positional row indices.
    Missing entity-key values are grouped together.
    """
    working = dataframe.reset_index(drop=True)

    grouped = working.groupby(
        list(entity_keys),
        dropna=False,
        sort=False,
        observed=True,
    )

    for group_key, positions in grouped.indices.items():
        if len(entity_keys) == 1:
            key_values = (group_key,)
        else:
            key_values = tuple(group_key)

        yield key_values, list(positions)


def _unique_values(values):
    unique = []
    seen = set()

    for value in values:
        if _is_missing(value):
            continue

        normalized = normalize_entity_value(value)

        if normalized not in seen:
            unique.append(value)
            seen.add(normalized)

    return unique


def _validate_optional_column(dataframe, column, name):
    if column is not None:
        if not isinstance(column, str) or not column.strip():
            raise ValueError(f"{name} must be a non-empty column name.")

        if column not in dataframe.columns:
            raise ValueError(f"{name} column not found: {column}")


def detect_conflicts(
    dataframe: pd.DataFrame,
    entity_keys: list[str],
    fields: list[str],
    source_column: str | None = None,
) -> dict[str, Any]:
    """
    Detect different non-null values for the same entity and field.

    Values are compared after text normalization.
    Original values are retained in the conflict report.
    """

    _validate_dataframe(dataframe, entity_keys, fields)
    _validate_optional_column(
        dataframe,
        source_column,
        "source_column",
    )

    working = dataframe.reset_index(drop=True)
    conflicts = []

    for key_values, positions in _entity_groups(
        working,
        entity_keys,
    ):
        entity = dict(zip(entity_keys, key_values))

        for field in fields:
            values = [
                working.iloc[position][field]
                for position in positions
            ]

            unique = _unique_values(values)

            if len(unique) <= 1:
                continue

            entries = []

            for position in positions:
                value = working.iloc[position][field]

                if _is_missing(value):
                    continue

                entry = {
                    "row_position": position,
                    "value": value,
                }

                if source_column is not None:
                    entry["source"] = working.iloc[position][source_column]

                entries.append(entry)

            conflicts.append({
                "entity": entity,
                "field": field,
                "distinct_value_count": len(unique),
                "values": entries,
                "status": "conflict_detected",
            })

    return {
        "conflicts": conflicts,
        "statistics": {
            "record_count": len(working),
            "entity_count": sum(
                1 for _ in _entity_groups(working, entity_keys)
            ),
            "fields_checked": len(fields),
            "conflict_count": len(conflicts),
            "conflicting_entity_field_count": len(conflicts),
        },
    }


def _select_source_priority(
    working,
    positions,
    field,
    source_column,
    source_priority,
):
    if source_column is None:
        raise ValueError(
            "source_column is required for source_priority strategy."
        )

    if not isinstance(source_priority, dict) or not source_priority:
        raise ValueError(
            "source_priority must be a non-empty dictionary."
        )

    candidates = []

    for position in positions:
        row = working.iloc[position]
        value = row[field]

        if _is_missing(value):
            continue

        source = row[source_column]

        if _is_missing(source) or source not in source_priority:
            continue

        priority = source_priority[source]

        if (
            isinstance(priority, bool)
            or not isinstance(priority, (int, float))
        ):
            raise ValueError("Source priorities must be numeric.")

        candidates.append((priority, position, value, source))

    if not candidates:
        raise ValueError(
            f"No valid prioritized source found for field '{field}'."
        )

    candidates.sort(key=lambda item: (item[0], item[1]))

    priority, position, value, source = candidates[0]

    return value, position, source


def _select_latest(
    working,
    positions,
    field,
    timestamp_column,
    source_column,
):
    if timestamp_column is None:
        raise ValueError(
            "timestamp_column is required for latest_wins strategy."
        )

    candidates = []

    for position in positions:
        row = working.iloc[position]
        value = row[field]

        if _is_missing(value):
            continue

        timestamp = pd.to_datetime(
            row[timestamp_column],
            errors="coerce",
            utc=True,
        )

        if pd.isna(timestamp):
            continue

        source = (
            row[source_column]
            if source_column is not None
            else None
        )

        candidates.append((timestamp, position, value, source))

    if not candidates:
        raise ValueError(
            f"No valid timestamped value found for field '{field}'."
        )

    candidates.sort(
        key=lambda item: (item[0], -item[1]),
        reverse=True,
    )

    timestamp, position, value, source = candidates[0]

    return value, position, source


def _most_complete_position(working, positions, fields):
    def completeness(position):
        row = working.iloc[position]
        return sum(
            not _is_missing(row[field])
            for field in fields
        )

    return max(
        positions,
        key=lambda position: (completeness(position), -position),
    )


def resolve_conflicts(
    dataframe: pd.DataFrame,
    entity_keys: list[str],
    fields: list[str],
    strategy: str = "manual",
    source_column: str | None = None,
    source_priority: dict | None = None,
    timestamp_column: str | None = None,
) -> dict[str, Any]:
    """
    Resolve records belonging to the same entity.

    source_priority:
        Lower numeric value means higher source priority.

    latest_wins:
        Uses the newest valid timestamp for each conflicting field.

    most_complete:
        Selects the most complete record as the preferred record
        for conflicting fields.

    manual:
        Leaves conflicting fields as null for human review.

    Non-conflicting values are retained.
    """

    _validate_dataframe(dataframe, entity_keys, fields)

    if strategy not in SUPPORTED_STRATEGIES:
        raise ValueError(
            f"Unsupported strategy. Choose from {sorted(SUPPORTED_STRATEGIES)}"
        )

    _validate_optional_column(
        dataframe,
        source_column,
        "source_column",
    )

    _validate_optional_column(
        dataframe,
        timestamp_column,
        "timestamp_column",
    )

    if strategy == "source_priority" and source_column is None:
        raise ValueError(
            "source_column is required for source_priority."
        )

    if strategy == "latest_wins" and timestamp_column is None:
        raise ValueError(
            "timestamp_column is required for latest_wins."
        )

    working = dataframe.reset_index(drop=True)
    output_records = []
    audit_trail = []

    conflict_report = detect_conflicts(
        working,
        entity_keys,
        fields,
        source_column=source_column,
    )

    conflict_lookup = {
        (
            tuple(
                normalize_entity_value(value)
                for value in conflict["entity"].values()
            ),
            conflict["field"],
        )
        for conflict in conflict_report["conflicts"]
    }

    unresolved_count = 0
    resolved_count = 0

    for key_values, positions in _entity_groups(
        working,
        entity_keys,
    ):
        entity = dict(zip(entity_keys, key_values))

        base_position = positions[0]
        output = working.iloc[base_position].to_dict()

        complete_position = None

        if strategy == "most_complete":
            complete_position = _most_complete_position(
                working,
                positions,
                fields,
            )

        for field in fields:
            values = [
                working.iloc[position][field]
                for position in positions
            ]

            unique = _unique_values(values)

            if not unique:
                output[field] = None
                continue

            if len(unique) == 1:
                first_valid = next(
                    value for value in values
                    if not _is_missing(value)
                )
                output[field] = first_valid
                continue

            if strategy == "manual":
                output[field] = None

                audit_trail.append({
                    "entity": entity,
                    "field": field,
                    "strategy": strategy,
                    "status": "unresolved",
                    "selected_value": None,
                    "selected_row_position": None,
                    "selected_source": None,
                    "reason": "Manual review required.",
                })

                unresolved_count += 1
                continue

            if strategy == "source_priority":
                selected = _select_source_priority(
                    working,
                    positions,
                    field,
                    source_column,
                    source_priority,
                )

            elif strategy == "latest_wins":
                selected = _select_latest(
                    working,
                    positions,
                    field,
                    timestamp_column,
                    source_column,
                )

            else:
                selected_row = working.iloc[complete_position]
                selected_value = selected_row[field]

                if _is_missing(selected_value):
                    # The most complete record may still lack this field.
                    # Fall back to the first available value.
                    selected_position = next(
                        position for position in positions
                        if not _is_missing(
                            working.iloc[position][field]
                        )
                    )
                    selected_value = working.iloc[
                        selected_position
                    ][field]
                else:
                    selected_position = complete_position

                selected_source = (
                    working.iloc[selected_position][source_column]
                    if source_column is not None
                    else None
                )

                selected = (
                    selected_value,
                    selected_position,
                    selected_source,
                )

            selected_value, selected_position, selected_source = selected

            output[field] = selected_value

            audit_trail.append({
                "entity": entity,
                "field": field,
                "strategy": strategy,
                "status": "resolved",
                "selected_value": selected_value,
                "selected_row_position": selected_position,
                "selected_source": selected_source,
                "reason": f"Resolved using {strategy}.",
            })

            resolved_count += 1

        output_records.append(output)

    result_dataframe = pd.DataFrame(
        output_records,
        columns=working.columns,
    )

    return {
        "dataframe": result_dataframe.reset_index(drop=True),
        "audit_trail": audit_trail,
        "statistics": {
            "input_rows": len(working),
            "output_rows": len(result_dataframe),
            "entities": len(output_records),
            "conflicts_detected": len(
                conflict_report["conflicts"]
            ),
            "conflicts_resolved": resolved_count,
            "conflicts_unresolved": unresolved_count,
            "strategy": strategy,
        },
    }
