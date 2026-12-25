import re
from difflib import SequenceMatcher
from itertools import combinations
from typing import Any


TYPE_COMPATIBILITY = {
    "integer": {"integer", "number"},
    "number": {"integer", "number"},
    "string": {"string"},
    "boolean": {"boolean"},
    "datetime": {"datetime", "string"},
    "array": {"array"},
    "object": {"object"},
    "null": {"null"},
}


def normalize_column_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def calculate_name_similarity(first: str, second: str) -> float:
    first_normalized = normalize_column_name(first)
    second_normalized = normalize_column_name(second)

    if not first_normalized or not second_normalized:
        return 0.0

    if first_normalized == second_normalized:
        return 1.0

    return SequenceMatcher(
        None,
        first_normalized,
        second_normalized
    ).ratio()


def are_types_compatible(first: str, second: str) -> bool:
    first = str(first).lower()
    second = str(second).lower()

    return second in TYPE_COMPATIBILITY.get(first, {first})


def calculate_match_confidence(
    first_column: dict[str, Any],
    second_column: dict[str, Any],
) -> dict[str, Any]:

    name_score = calculate_name_similarity(
        first_column["name"],
        second_column["name"]
    )

    compatible = are_types_compatible(
        first_column["data_type"],
        second_column["data_type"]
    )

    confidence = (
        name_score * 0.85
        + (0.15 if compatible else 0.0)
    )

    return {
        "name_similarity": round(name_score, 4),
        "type_compatible": compatible,
        "confidence": round(confidence, 4),
    }


def match_schemas(
    source_schemas: list[dict[str, Any]],
    minimum_confidence: float = 0.65,
) -> dict[str, Any]:

    if not 0.0 <= minimum_confidence <= 1.0:
        raise ValueError(
            "minimum_confidence must be between 0 and 1."
        )

    if len(source_schemas) < 2:
        raise ValueError(
            "At least two source schemas are required."
        )

    matches = []

    for first_source, second_source in combinations(
        source_schemas, 2
    ):
        for first_column in first_source.get("columns", []):
            for second_column in second_source.get("columns", []):

                result = calculate_match_confidence(
                    first_column,
                    second_column
                )

                if result["confidence"] < minimum_confidence:
                    continue

                matches.append({
                    "source_a": {
                        "source_file_id": first_source["source_file_id"],
                        "filename": first_source["filename"],
                        "column": first_column["name"],
                        "data_type": first_column["data_type"],
                    },
                    "source_b": {
                        "source_file_id": second_source["source_file_id"],
                        "filename": second_source["filename"],
                        "column": second_column["name"],
                        "data_type": second_column["data_type"],
                    },
                    **result,
                })

    matches.sort(
        key=lambda item: item["confidence"],
        reverse=True
    )

    return {
        "status": "completed",
        "source_count": len(source_schemas),
        "minimum_confidence": minimum_confidence,
        "match_count": len(matches),
        "matches": matches,
    }
