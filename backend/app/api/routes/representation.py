
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from pathlib import Path

from app.core.storage_paths import resolve_stored_path
from app.database.connection import get_db
from app.models import DataSource
from app.interpretation.service import interpret_file
from app.representation.service import normalize_interpretation
from app.security.service import get_current_user, require_permission
from app.security.authorization import check_dataset_access
from app.security.masking import get_masking_policies, mask_representation_payload
from app.representation.repository import (
    save_representation,
    load_representation,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/representations",
    tags=["Universal Data Representation"],
)


@router.post(
    "/from-file/{file_id}",
    status_code=status.HTTP_201_CREATED,
)
def create_representation_from_file(
    file_id: int,
    current_user=Depends(require_permission('representation:run')),
    db: Session = Depends(get_db),
):
    """
    Interpret an uploaded file, normalize its contents,
    and persist the resulting universal representation.
    """

    data_source = db.get(DataSource, file_id)

    if data_source is None:
        raise HTTPException(
            status_code=404,
            detail="Uploaded file record not found.",
        )

    check_dataset_access(db, current_user, data_source.id, "read")

    file_path = resolve_stored_path(data_source.file_path)

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="The physical uploaded file could not be found.",
        )

    try:
        # 1. Interpret the original uploaded file.
        interpreted_result = interpret_file(file_path)

        detection = interpreted_result["file_detection"]
        interpretation = interpreted_result["interpretation"]

        # 2. Normalize the interpretation into UDRE.
        representation = normalize_interpretation(
            file_id=data_source.id,
            original_filename=data_source.filename,
            storage_filename=file_path.name,
            file_format=detection["format"],
            file_size_bytes=file_path.stat().st_size,
            interpretation=interpretation,
        )

        # 3. Persist the representation artifact.
        artifact_path = save_representation(representation)

        # 4. Return the created representation.
        return {
            "success": True,
            "message": "Universal data representation created successfully.",
            "representation_id": representation.representation_id,
            "file_id": data_source.id,
            "filename": data_source.filename,
            "content_type": representation.content_type,
            "artifact_saved": True,
            "quality": representation.quality.model_dump(mode="json"),
            "tables": [
                {
                    "name": table.name,
                    "row_count": table.row_count,
                    "column_count": len(table.columns),
                }
                for table in representation.tables
            ],
            "document": (
                {
                    "page_count": representation.document.page_count,
                    "character_count": representation.document.character_count,
                }
                if representation.document
                else None
            ),
        }

    except NotImplementedError as error:
        raise HTTPException(
            status_code=501,
            detail=str(error),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="The required file or representation artifact was not found.",
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Representation creation failed for file ID %s",
            file_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Representation creation failed. Check backend logs.",
        )


@router.get("/{representation_id}")
def get_representation(
    representation_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieve a representation with masking applied to tabular previews.
    """
    try:
        representation = load_representation(representation_id)
        source_file_id = representation.source.file_id

        if source_file_id is None:
            raise HTTPException(
                status_code=404,
                detail="Representation source not found."
            )

        check_dataset_access(db, current_user, source_file_id, "read")

        payload = representation.model_dump(mode="json")
        policies = get_masking_policies(db, source_file_id)

        payload = mask_representation_payload(payload, policies)

        return {
            "success": True,
            "representation": payload,
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Representation not found.",
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Representation retrieval failed for ID %s",
            representation_id,
        )
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve representation. Check backend logs.",
        )


@router.get("/{representation_id}/metadata")
def get_representation_metadata(
    representation_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieve lightweight metadata without returning
    the complete representation preview.
    """

    try:
        representation = load_representation(representation_id)
        source_file_id = representation.source.file_id
        if source_file_id is None:
            raise HTTPException(status_code=404, detail="Representation source not found.")
        check_dataset_access(db, current_user, source_file_id, "read")

        return {
            "success": True,
            "representation_id": representation.representation_id,
            "representation_version": representation.representation_version,
            "content_type": representation.content_type,
            "source": representation.source.model_dump(mode="json"),
            "quality": representation.quality.model_dump(mode="json"),
            "table_count": len(representation.tables),
            "tables": [
                {
                    "name": table.name,
                    "row_count": table.row_count,
                    "column_count": len(table.columns),
                }
                for table in representation.tables
            ],
            "document": (
                {
                    "page_count": representation.document.page_count,
                    "character_count": representation.document.character_count,
                }
                if representation.document
                else None
            ),
            "created_at": representation.created_at.isoformat(),
            "metadata": representation.metadata,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Representation not found.",
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Representation metadata retrieval failed for ID %s",
            representation_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve representation metadata. Check backend logs.",
        )
