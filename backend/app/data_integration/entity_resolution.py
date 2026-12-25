import math
import re
import unicodedata
from difflib import SequenceMatcher
from itertools import combinations
from typing import Any

import pandas as pd


def normalize_entity_value(value: Any) -> str:
    """Normalize a scalar value for entity comparison."""
    if value is None:
        return ""

    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        raise TypeError("Entity values must be scalar values.")

    text = unicodedata.normalize("NFKD", str(value))
    text = text.encode("ascii", "ignore").decode("ascii")
    text = text.casefold().strip()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def similarity_score(value_a: Any, value_b: Any) -> float:
    """Return normalized string similarity between 0.0 and 1.0."""
    first = normalize_entity_value(value_a)
    second = normalize_entity_value(value_b)

    if not first or not second:
        return 0.0

    if first == second:
        return 1.0

    return round(
        SequenceMatcher(None, first, second).ratio(),
        4,
    )


def _validate_fields(fields):
    if not isinstance(fields, (list, tuple)) or not fields:
        raise ValueError("At least one comparison field is required.")

    if not all(
        isinstance(field, str) and field.strip()
        for field in fields
    ):
        raise ValueError("Fields must contain non-empty strings.")

    if len(fields) != len(set(fields)):
        raise ValueError("Duplicate comparison fields are not allowed.")


def _validate_weights(fields, weights):
    if weights is None:
        return {field: 1.0 for field in fields}

    if not isinstance(weights, dict):
        raise TypeError("weights must be a dictionary.")

    unknown = set(weights) - set(fields)
    if unknown:
        raise ValueError(f"Unknown weight fields: {sorted(unknown)}")

    resolved = {
        field: float(weights.get(field, 1.0))
        for field in fields
    }

    if any(
        not math.isfinite(weight) or weight < 0
        for weight in resolved.values()
    ):
        raise ValueError("Weights must be finite and non-negative.")

    if sum(resolved.values()) <= 0:
        raise ValueError("At least one weight must be positive.")

    return resolved


def _validate_threshold(threshold):
    if (
        isinstance(threshold, bool)
        or not isinstance(threshold, (int, float))
        or not math.isfinite(threshold)
        or not 0 <= threshold <= 1
    ):
        raise ValueError("threshold must be between 0 and 1.")


def _validate_dataframe(dataframe, fields):
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("dataframe must be a pandas DataFrame.")

    if dataframe.columns.duplicated().any():
        raise ValueError("DataFrame contains duplicate column names.")

    missing = [field for field in fields if field not in dataframe.columns]

    if missing:
        raise ValueError(f"Missing comparison columns: {missing}")


def compare_records(
    record_a: dict,
    record_b: dict,
    fields: list[str],
    weights: dict | None = None,
) -> dict:
    """Compare two records using weighted field similarity."""

    _validate_fields(fields)

    if not isinstance(record_a, dict) or not isinstance(record_b, dict):
        raise TypeError("Both records must be dictionaries.")

    resolved_weights = _validate_weights(fields, weights)

    field_scores = {}
    weighted_total = 0.0
    active_weight = 0.0
    exact_fields = []

    for field in fields:
        value_a = record_a.get(field)
        value_b = record_b.get(field)

        normalized_a = normalize_entity_value(value_a)
        normalized_b = normalize_entity_value(value_b)

        if not normalized_a or not normalized_b:
            field_scores[field] = None
            continue

        score = similarity_score(value_a, value_b)
        field_scores[field] = score

        weight = resolved_weights[field]

        if weight > 0:
            weighted_total += score * weight
            active_weight += weight

        if normalized_a == normalized_b:
            exact_fields.append(field)

    confidence = (
        round(weighted_total / active_weight, 4)
        if active_weight > 0
        else 0.0
    )

    return {
        "confidence": confidence,
        "field_scores": field_scores,
        "exact_fields": exact_fields,
        "compared_fields": sum(
            score is not None for score in field_scores.values()
        ),
    }


def find_exact_duplicate_groups(
    dataframe: pd.DataFrame,
    fields: list[str],
) -> list[dict]:
    """Find groups with identical values across selected fields."""

    _validate_fields(fields)
    _validate_dataframe(dataframe, fields)

    working = dataframe[fields]

    groups = []

    for _, group in working.groupby(
        fields,
        dropna=False,
        sort=False,
    ):
        if len(group) > 1:
            positions = [
                int(dataframe.index.get_loc(index))
                for index in group.index
            ]

            groups.append({
                "row_indices": positions,
                "duplicate_count": len(positions),
            })

    return groups


def find_duplicate_candidates(
    dataframe: pd.DataFrame,
    fields: list[str],
    threshold: float = 0.85,
    weights: dict | None = None,
    max_comparisons: int = 100000,
) -> dict:
    """
    Find fuzzy duplicate candidate pairs.

    Row indices in the output are positional indices, not DataFrame labels.
    Every possible pair is compared until the configured safety limit.
    """

    _validate_fields(fields)
    _validate_dataframe(dataframe, fields)
    _validate_threshold(threshold)

    if (
        isinstance(max_comparisons, bool)
        or not isinstance(max_comparisons, int)
        or max_comparisons < 1
    ):
        raise ValueError("max_comparisons must be a positive integer.")

    resolved_weights = _validate_weights(fields, weights)

    row_count = len(dataframe)
    possible_comparisons = row_count * (row_count - 1) // 2

    if possible_comparisons > max_comparisons:
        raise ValueError(
            f"Comparison limit exceeded: {possible_comparisons} "
            f"possible pairs, limit is {max_comparisons}."
        )

    records = dataframe[fields].to_dict(orient="records")
    candidates = []

    for index_a, index_b in combinations(range(row_count), 2):
        comparison = compare_records(
            records[index_a],
            records[index_b],
            fields,
            resolved_weights,
        )

        if comparison["compared_fields"] == 0:
            continue

        if comparison["confidence"] >= threshold:
            candidates.append({
                "row_a": index_a,
                "row_b": index_b,
                "confidence": comparison["confidence"],
                "field_scores": comparison["field_scores"],
                "exact_fields": comparison["exact_fields"],
            })

    candidates.sort(
        key=lambda item: item["confidence"],
        reverse=True,
    )

    return {
        "candidates": candidates,
        "statistics": {
            "record_count": row_count,
            "possible_comparisons": possible_comparisons,
            "actual_comparisons": possible_comparisons,
            "candidate_count": len(candidates),
            "threshold": float(threshold),
            "comparison_fields": list(fields),
        },
    }


def group_duplicate_candidates(candidates: list[dict]) -> list[dict]:
    """
    Group candidate pairs using connected components.

    Transitive grouping can combine A-B and B-C even when A-C
    was not independently above the matching threshold.
    """

    if not isinstance(candidates, list):
        raise TypeError("candidates must be a list.")

    parent = {}

    def find(node):
        parent.setdefault(node, node)

        if parent[node] != node:
            parent[node] = find(parent[node])

        return parent[node]

    def union(first, second):
        root_a = find(first)
        root_b = find(second)

        if root_a != root_b:
            parent[root_b] = root_a

    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise TypeError("Each candidate must be a dictionary.")

        if "row_a" not in candidate or "row_b" not in candidate:
            raise ValueError("Candidate requires row_a and row_b.")

        row_a = candidate["row_a"]
        row_b = candidate["row_b"]

        if (
            isinstance(row_a, bool)
            or isinstance(row_b, bool)
            or not isinstance(row_a, int)
            or not isinstance(row_b, int)
            or row_a < 0
            or row_b < 0
            or row_a == row_b
        ):
            raise ValueError("Candidate row indices are invalid.")

        union(row_a, row_b)

    components = {}

    for node in parent:
        root = find(node)
        components.setdefault(root, []).append(node)

    groups = [
        sorted(nodes)
        for nodes in components.values()
        if len(nodes) > 1
    ]

    groups.sort(key=lambda group: group[0])

    return [
        {
            "group_id": index + 1,
            "row_indices": group,
            "record_count": len(group),
        }
        for index, group in enumerate(groups)
    ]


def build_resolution_report(
    dataframe: pd.DataFrame,
    fields: list[str],
    threshold: float = 0.85,
    weights: dict | None = None,
    max_comparisons: int = 100000,
) -> dict:
    """Build exact and fuzzy duplicate analysis report."""

    exact_groups = find_exact_duplicate_groups(
        dataframe,
        fields,
    )

    fuzzy_result = find_duplicate_candidates(
        dataframe,
        fields,
        threshold=threshold,
        weights=weights,
        max_comparisons=max_comparisons,
    )

    candidate_groups = group_duplicate_candidates(
        fuzzy_result["candidates"]
    )

    return {
        "summary": {
            "record_count": len(dataframe),
            "exact_duplicate_group_count": len(exact_groups),
            "exact_duplicate_record_count": sum(
                group["duplicate_count"] for group in exact_groups
            ),
            "fuzzy_candidate_count": len(
                fuzzy_result["candidates"]
            ),
            "candidate_group_count": len(candidate_groups),
        },
        "exact_duplicate_groups": exact_groups,
        "fuzzy_candidates": fuzzy_result["candidates"],
        "candidate_groups": candidate_groups,
        "statistics": fuzzy_result["statistics"],
    }
