from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models import User
from app.security.service import get_current_user, require_permission

from app.workflow import repository as repo
from app.workflow.schemas import (
    WorkflowDefinitionCreate,
    WorkflowValidationResponse,
)
from app.workflow.graph_validator import (
    WorkflowValidationError,
    validate_workflow_graph,
)
from app.workflow.execution_service import (
    execute_workflow,
    WorkflowExecutionError,
)
from app.workflow.handlers import get_default_workflow_handlers


router = APIRouter(
    prefix="/api/v1/workflows",
    tags=["Workflow Orchestration"],
)


class WorkflowRunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_data: dict[str, Any] = Field(default_factory=dict)


def authenticated_owner_id(
    current_user=Depends(get_current_user),
):
    return current_user.id


def serialize_datetime(value):
    return value.isoformat() if value else None


def serialize_definition(record):
    return {
        "id": record.id,
        "owner_id": record.owner_id,
        "name": record.name,
        "description": record.description,
        "version": record.version,
        "definition": record.definition,
        "is_active": record.is_active,
        "created_at": serialize_datetime(record.created_at),
        "updated_at": serialize_datetime(record.updated_at),
    }


def serialize_run(record):
    return {
        "id": record.id,
        "workflow_id": record.workflow_id,
        "owner_id": record.owner_id,
        "status": record.status,
        "input_data": record.input_data,
        "execution_context": record.execution_context,
        "result_data": record.result_data,
        "error_message": record.error_message,
        "created_at": serialize_datetime(record.created_at),
        "started_at": serialize_datetime(record.started_at),
        "completed_at": serialize_datetime(record.completed_at),
    }


def serialize_task(record):
    return {
        "id": record.id,
        "run_id": record.run_id,
        "node_id": record.node_id,
        "task_name": record.task_name,
        "task_type": record.task_type,
        "sequence": record.sequence,
        "status": record.status,
        "configuration": record.configuration,
        "input_data": record.input_data,
        "output_data": record.output_data,
        "attempt": record.attempt,
        "error_message": record.error_message,
        "created_at": serialize_datetime(record.created_at),
        "started_at": serialize_datetime(record.started_at),
        "completed_at": serialize_datetime(record.completed_at),
    }


def serialize_event(record):
    return {
        "id": record.id,
        "run_id": record.run_id,
        "task_id": record.task_id,
        "event_type": record.event_type,
        "message": record.message,
        "details": record.details,
        "created_at": serialize_datetime(record.created_at),
    }


def get_owned_workflow(db, workflow_id: str, owner_id: int):
    record = repo.get_workflow_definition(
        db,
        workflow_id,
        owner_id,
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Workflow not found.",
        )

    return record


def get_owned_run(db, run_id: str, owner_id: int):
    record = repo.get_workflow_run(
        db,
        run_id,
        owner_id,
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Workflow run not found.",
        )

    return record


# ============================================================
# 1. VALIDATE WORKFLOW GRAPH
# ============================================================

@router.post(
    "/validate",
    response_model=WorkflowValidationResponse,
)
def validate_definition(
    request: WorkflowDefinitionCreate,
):
    try:
        result = validate_workflow_graph(request)

        return {
            "valid": result["valid"],
            "workflow_name": result["workflow_name"],
            "node_count": result["node_count"],
            "execution_order": result["execution_order"],
            "message": result["message"],
        }

    except WorkflowValidationError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )


# ============================================================
# 2. CREATE WORKFLOW DEFINITION
# ============================================================

@router.post(
    "/definitions",
    status_code=status.HTTP_201_CREATED,
)
def create_definition(
    request: WorkflowDefinitionCreate,
    owner_id: int = Depends(authenticated_owner_id),
    authorized_user: User = Depends(require_permission("workflow:run")),
    db: Session = Depends(get_db),
):
    try:
        validated = validate_workflow_graph(request)

        definition = request.model_dump(mode="json")


        record = repo.create_workflow_definition(
            db=db,
            owner_id=owner_id,
            name=request.name,
            definition=definition,
            description=request.description,
        )

        db.commit()
        db.refresh(record)

        return serialize_definition(record)

    except WorkflowValidationError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))

    except Exception:
        db.rollback()
        raise


# ============================================================
# 3. LIST WORKFLOW DEFINITIONS
# ============================================================

@router.get("/definitions")
def list_definitions(
    owner_id: int = Depends(authenticated_owner_id),
    include_inactive: bool = Query(False),
    db: Session = Depends(get_db),
):
    records = repo.list_workflow_definitions(
        db,
        owner_id,
        include_inactive=include_inactive,
    )

    return {
        "count": len(records),
        "items": [
            serialize_definition(record)
            for record in records
        ],
    }


# ============================================================
# 4. GET WORKFLOW DEFINITION
# ============================================================

@router.get("/definitions/{workflow_id}")
def get_definition(
    workflow_id: str,
    owner_id: int = Depends(authenticated_owner_id),
    db: Session = Depends(get_db),
):
    record = get_owned_workflow(
        db,
        workflow_id,
        owner_id,
    )

    return serialize_definition(record)


# ============================================================
# 5. UPDATE WORKFLOW DEFINITION
# ============================================================

@router.put("/definitions/{workflow_id}")
def update_definition(
    workflow_id: str,
    request: WorkflowDefinitionCreate,
    owner_id: int = Depends(authenticated_owner_id),
    authorized_user: User = Depends(require_permission("workflow:run")),
    db: Session = Depends(get_db),
):
    get_owned_workflow(
        db,
        workflow_id,
        owner_id,
    )

    try:
        validated = validate_workflow_graph(request)

        definition = request.model_dump(mode="json")


        record = repo.update_workflow_definition(
            db,
            workflow_id,
            owner_id,
            {
                "name": request.name,
                "description": request.description,
                "definition": definition,
            },
        )

        if record is None:
            raise HTTPException(
                status_code=404,
                detail="Workflow not found.",
            )

        db.commit()
        db.refresh(record)

        return serialize_definition(record)

    except WorkflowValidationError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


# ============================================================
# 6. ACTIVATE / DEACTIVATE WORKFLOW
# ============================================================

@router.patch("/definitions/{workflow_id}/active")
def set_definition_active(
    workflow_id: str,
    is_active: bool = Query(...),
    owner_id: int = Depends(authenticated_owner_id),
    authorized_user: User = Depends(require_permission("workflow:run")),
    db: Session = Depends(get_db),
):
    record = repo.set_workflow_active(
        db,
        workflow_id,
        owner_id,
        is_active,
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Workflow not found.",
        )

    db.commit()
    db.refresh(record)

    return serialize_definition(record)


# ============================================================
# 7. CREATE WORKFLOW RUN
# ============================================================

@router.post(
    "/definitions/{workflow_id}/runs",
    status_code=status.HTTP_201_CREATED,
)
def create_run(
    workflow_id: str,
    request: WorkflowRunCreate,
    owner_id: int = Depends(authenticated_owner_id),
    authorized_user: User = Depends(require_permission("workflow:run")),
    db: Session = Depends(get_db),
):
    get_owned_workflow(
        db,
        workflow_id,
        owner_id,
    )

    try:
        run_input = dict(request.input_data)

        # The server-controlled owner ID must not be overridden
        # by the caller's workflow input.
        run_input["owner_id"] = owner_id

        record = repo.create_workflow_run(
            db,
            workflow_id,
            owner_id,
            run_input,
        )

        db.commit()
        db.refresh(record)

        return serialize_run(record)

    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))

    except Exception:
        db.rollback()
        raise


# ============================================================
# 8. LIST WORKFLOW RUNS
# ============================================================

@router.get("/runs")
def list_runs(
    owner_id: int = Depends(authenticated_owner_id),
    workflow_id: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    records = repo.list_workflow_runs(
        db,
        owner_id,
        workflow_id,
        limit,
        offset,
    )

    return {
        "count": len(records),
        "items": [
            serialize_run(record)
            for record in records
        ],
    }


# ============================================================
# 9. EXECUTE WORKFLOW RUN
# ============================================================

@router.post("/runs/{run_id}/execute")
def execute_run(
    run_id: str,
    owner_id: int = Depends(authenticated_owner_id),
    authorized_user: User = Depends(require_permission("workflow:run")),
    db: Session = Depends(get_db),
):
    get_owned_run(
        db,
        run_id,
        owner_id,
    )

    try:
        result = execute_workflow(
            db=db,
            run_id=run_id,
            owner_id=owner_id,
            handlers=get_default_workflow_handlers(),
        )

        return result

    except WorkflowExecutionError as exc:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Workflow execution failed unexpectedly.",
        )


# ============================================================
# 10. GET WORKFLOW RUN
# ============================================================

@router.get("/runs/{run_id}")
def get_run(
    run_id: str,
    owner_id: int = Depends(authenticated_owner_id),
    db: Session = Depends(get_db),
):
    record = get_owned_run(
        db,
        run_id,
        owner_id,
    )

    return serialize_run(record)


# ============================================================
# 11. GET WORKFLOW TASKS
# ============================================================

@router.get("/runs/{run_id}/tasks")
def get_run_tasks(
    run_id: str,
    owner_id: int = Depends(authenticated_owner_id),
    db: Session = Depends(get_db),
):
    get_owned_run(
        db,
        run_id,
        owner_id,
    )

    records = repo.list_workflow_tasks(
        db,
        run_id,
    )

    return {
        "count": len(records),
        "items": [
            serialize_task(record)
            for record in records
        ],
    }


# ============================================================
# 12. GET WORKFLOW EVENTS
# ============================================================

@router.get("/runs/{run_id}/events")
def get_run_events(
    run_id: str,
    owner_id: int = Depends(authenticated_owner_id),
    db: Session = Depends(get_db),
):
    get_owned_run(
        db,
        run_id,
        owner_id,
    )

    records = repo.list_workflow_events(
        db,
        run_id,
    )

    return {
        "count": len(records),
        "items": [
            serialize_event(record)
            for record in records
        ],
    }


# ============================================================
# 13. GET WORKFLOW RESULT
# ============================================================

@router.get("/runs/{run_id}/result")
def get_run_result(
    run_id: str,
    owner_id: int = Depends(authenticated_owner_id),
    db: Session = Depends(get_db),
):
    record = get_owned_run(
        db,
        run_id,
        owner_id,
    )

    if record.result_data is None:
        raise HTTPException(
            status_code=404,
            detail="Workflow result is not available yet.",
        )

    return {
        "run_id": record.id,
        "workflow_id": record.workflow_id,
        "status": record.status,
        "result": record.result_data,
    }
