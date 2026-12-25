from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import DataSource
from app.security.database_models import (
    DatasetClassification,
    ColumnClassification,
)

CLASSIFICATION_LEVELS = {
    "public",
    "internal",
    "confidential",
    "restricted",
}

MASKING_STRATEGIES = {
    "none",
    "redact",
    "partial",
    "email",
    "last4",
}


def validate_classification(value: str):
    value = value.strip().lower()

    if value not in CLASSIFICATION_LEVELS:
        raise ValueError(
            f"Classification must be one of: {sorted(CLASSIFICATION_LEVELS)}"
        )

    return value


def classify_dataset(
    db: Session,
    source_id: int,
    classification: str,
    user_id: int,
    description: str | None = None,
):
    if db.get(DataSource, source_id) is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    classification = validate_classification(classification)

    record = db.get(DatasetClassification, source_id)

    if record is None:
        record = DatasetClassification(
            data_source_id=source_id,
            classification=classification,
            description=description,
            classified_by=user_id,
        )
        db.add(record)
    else:
        record.classification = classification
        record.description = description
        record.classified_by = user_id
        record.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(record)
    return record


def classify_column(
    db: Session,
    source_id: int,
    column_name: str,
    classification: str,
    masking_strategy: str,
    user_id: int,
):
    if db.get(DataSource, source_id) is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    classification = validate_classification(classification)
    masking_strategy = masking_strategy.strip().lower()

    if masking_strategy not in MASKING_STRATEGIES:
        raise ValueError(
            f"Masking strategy must be one of: {sorted(MASKING_STRATEGIES)}"
        )

    column_name = column_name.strip()

    if not column_name:
        raise ValueError("Column name cannot be empty.")

    record = db.query(ColumnClassification).filter(
        ColumnClassification.data_source_id == source_id,
        ColumnClassification.column_name == column_name,
    ).first()

    if record is None:
        record = ColumnClassification(
            data_source_id=source_id,
            column_name=column_name,
            classification=classification,
            masking_strategy=masking_strategy,
            updated_by=user_id,
        )
        db.add(record)
    else:
        record.classification = classification
        record.masking_strategy = masking_strategy
        record.updated_by = user_id
        record.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(record)
    return record


def get_dataset_classification(db: Session, source_id: int):
    return db.get(DatasetClassification, source_id)


def get_column_classifications(db: Session, source_id: int):
    return db.query(ColumnClassification).filter(
        ColumnClassification.data_source_id == source_id
    ).order_by(ColumnClassification.column_name).all()
