
import logging
from pathlib import Path
from app.core.storage_paths import resolve_stored_path, get_storage_directory

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models import DataSource
from app.interpretation.service import interpret_file
from app.security.service import get_current_user, require_permission
from app.security.authorization import check_dataset_access
from app.security.masking import get_masking_policies, mask_nested_records


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/interpretation",
    tags=["Universal Interpretation"]
)


@router.post("/{file_id}")
def interpret_uploaded_file(
    file_id: int,
    current_user=Depends(require_permission('interpretation:run')),
    db: Session = Depends(get_db)
):
    data_source = db.get(DataSource, file_id)

    if data_source is None:
        raise HTTPException(
            status_code=404,
            detail="Uploaded file record not found."
        )

    check_dataset_access(db, current_user, data_source.id, "read")

    file_path = resolve_stored_path(data_source.file_path)

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail=(
                "The file record exists, but the physical file "
                "could not be found in storage."
            )
        )

    try:
        result = interpret_file(file_path)

        policies = get_masking_policies(db, data_source.id)

        if isinstance(result, dict):
            interpretation = result.get("interpretation")

            if interpretation is not None:
                result["interpretation"] = mask_nested_records(
                    interpretation, policies
                )

        return {
            "file_id": data_source.id,
            "filename": data_source.filename,
            "success": True,
            "result": result
        }

    except NotImplementedError as error:
        raise HTTPException(status_code=501, detail=str(error))

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="The stored file could not be found."
        )

    except Exception:
        logger.exception(
            "Interpretation failed for file ID %s",
            file_id
        )
        raise HTTPException(
            status_code=500,
            detail="File interpretation failed. Check backend logs."
        )
