from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.workflow.database_models import (
    WorkflowDefinitionRecord,
    WorkflowRunRecord,
    WorkflowTaskRecord,
    WorkflowRunEventRecord,
)


# ==================================================
# WORKFLOW DEFINITIONS
# ==================================================

def create_workflow_definition(
    db: Session,
    owner_id: int,
    name: str,
    definition: dict[str, Any],
    description: str | None = None,
) -> WorkflowDefinitionRecord:

    record = WorkflowDefinitionRecord(
        owner_id=owner_id,
        name=name,
        description=description,
        definition=definition,
        version=1,
        is_active=True,
    )

    db.add(record)
    db.flush()

    return record


def get_workflow_definition(
    db: Session,
    workflow_id: str,
    owner_id: int | None = None,
) -> WorkflowDefinitionRecord | None:

    statement = select(WorkflowDefinitionRecord).where(
        WorkflowDefinitionRecord.id == workflow_id
    )

    if owner_id is not None:
        statement = statement.where(
            WorkflowDefinitionRecord.owner_id == owner_id
        )

    return db.scalars(statement).first()


def list_workflow_definitions(
    db: Session,
    owner_id: int,
    include_inactive: bool = False,
) -> list[WorkflowDefinitionRecord]:

    statement = select(WorkflowDefinitionRecord).where(
        WorkflowDefinitionRecord.owner_id == owner_id
    )

    if not include_inactive:
        statement = statement.where(
            WorkflowDefinitionRecord.is_active.is_(True)
        )

    statement = statement.order_by(
        WorkflowDefinitionRecord.created_at.desc()
    )

    return list(db.scalars(statement).all())


def update_workflow_definition(
    db: Session,
    workflow_id: str,
    owner_id: int,
    updates: dict[str, Any],
) -> WorkflowDefinitionRecord | None:

    record = get_workflow_definition(
        db,
        workflow_id,
        owner_id,
    )

    if record is None:
        return None

    allowed_fields = {
        "name",
        "description",
        "definition",
        "is_active",
    }

    unknown_fields = set(updates) - allowed_fields

    if unknown_fields:
        raise ValueError(
            f"Unsupported workflow fields: {sorted(unknown_fields)}"
        )

    for field, value in updates.items():
        setattr(record, field, value)

    if updates:
        record.version += 1

    db.flush()

    return record


def set_workflow_active(
    db: Session,
    workflow_id: str,
    owner_id: int,
    is_active: bool,
) -> WorkflowDefinitionRecord | None:

    return update_workflow_definition(
        db,
        workflow_id,
        owner_id,
        {"is_active": is_active},
    )


# ==================================================
# WORKFLOW EXECUTION RUNS
# ==================================================

def create_workflow_run(
    db: Session,
    workflow_id: str,
    owner_id: int,
    input_data: dict[str, Any] | None = None,
) -> WorkflowRunRecord:

    workflow = get_workflow_definition(
        db,
        workflow_id,
        owner_id,
    )

    if workflow is None:
        raise ValueError("Workflow not found or access denied.")

    if not workflow.is_active:
        raise ValueError("Cannot execute an inactive workflow.")

    record = WorkflowRunRecord(
        workflow_id=workflow_id,
        owner_id=owner_id,
        status="queued",
        input_data=input_data or {},
        execution_context={},
    )

    db.add(record)
    db.flush()

    return record


def get_workflow_run(
    db: Session,
    run_id: str,
    owner_id: int | None = None,
) -> WorkflowRunRecord | None:

    statement = select(WorkflowRunRecord).where(
        WorkflowRunRecord.id == run_id
    )

    if owner_id is not None:
        statement = statement.where(
            WorkflowRunRecord.owner_id == owner_id
        )

    return db.scalars(statement).first()


def list_workflow_runs(
    db: Session,
    owner_id: int,
    workflow_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[WorkflowRunRecord]:

    if limit < 1 or limit > 200:
        raise ValueError("Limit must be between 1 and 200.")

    if offset < 0:
        raise ValueError("Offset cannot be negative.")

    statement = select(WorkflowRunRecord).where(
        WorkflowRunRecord.owner_id == owner_id
    )

    if workflow_id is not None:
        statement = statement.where(
            WorkflowRunRecord.workflow_id == workflow_id
        )

    statement = statement.order_by(
        WorkflowRunRecord.created_at.desc()
    ).limit(limit).offset(offset)

    return list(db.scalars(statement).all())


def update_workflow_run(
    db: Session,
    run_id: str,
    updates: dict[str, Any],
    owner_id: int | None = None,
) -> WorkflowRunRecord | None:

    record = get_workflow_run(db, run_id, owner_id)

    if record is None:
        return None

    allowed_fields = {
        "status",
        "execution_context",
        "result_data",
        "error_message",
        "started_at",
        "completed_at",
    }

    unknown_fields = set(updates) - allowed_fields

    if unknown_fields:
        raise ValueError(
            f"Unsupported run fields: {sorted(unknown_fields)}"
        )

    for field, value in updates.items():
        setattr(record, field, value)

    db.flush()

    return record


# ==================================================
# WORKFLOW TASKS
# ==================================================

def create_workflow_task(
    db: Session,
    run_id: str,
    node_id: str,
    task_name: str,
    task_type: str,
    sequence: int,
    configuration: dict[str, Any] | None = None,
) -> WorkflowTaskRecord:

    run = get_workflow_run(db, run_id)

    if run is None:
        raise ValueError("Workflow run not found.")

    if sequence < 0:
        raise ValueError("Task sequence cannot be negative.")

    record = WorkflowTaskRecord(
        run_id=run_id,
        node_id=node_id,
        task_name=task_name,
        task_type=task_type,
        sequence=sequence,
        status="pending",
        configuration=configuration or {},
    )

    db.add(record)
    db.flush()

    return record


def get_workflow_task(
    db: Session,
    task_id: str,
) -> WorkflowTaskRecord | None:

    return db.get(WorkflowTaskRecord, task_id)


def list_workflow_tasks(
    db: Session,
    run_id: str,
) -> list[WorkflowTaskRecord]:

    statement = (
        select(WorkflowTaskRecord)
        .where(WorkflowTaskRecord.run_id == run_id)
        .order_by(WorkflowTaskRecord.sequence.asc())
    )

    return list(db.scalars(statement).all())


def update_workflow_task(
    db: Session,
    task_id: str,
    updates: dict[str, Any],
) -> WorkflowTaskRecord | None:

    record = get_workflow_task(db, task_id)

    if record is None:
        return None

    allowed_fields = {
        "status",
        "input_data",
        "output_data",
        "attempt",
        "error_message",
        "started_at",
        "completed_at",
    }

    unknown_fields = set(updates) - allowed_fields

    if unknown_fields:
        raise ValueError(
            f"Unsupported task fields: {sorted(unknown_fields)}"
        )

    for field, value in updates.items():
        setattr(record, field, value)

    db.flush()

    return record


# ==================================================
# WORKFLOW EXECUTION EVENTS
# ==================================================

def create_workflow_event(
    db: Session,
    run_id: str,
    event_type: str,
    message: str,
    task_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> WorkflowRunEventRecord:

    if get_workflow_run(db, run_id) is None:
        raise ValueError("Workflow run not found.")

    if task_id is not None:
        task = get_workflow_task(db, task_id)

        if task is None or task.run_id != run_id:
            raise ValueError(
                "Task does not belong to the specified workflow run."
            )

    record = WorkflowRunEventRecord(
        run_id=run_id,
        task_id=task_id,
        event_type=event_type,
        message=message,
        details=details or {},
    )

    db.add(record)
    db.flush()

    return record


def list_workflow_events(
    db: Session,
    run_id: str,
) -> list[WorkflowRunEventRecord]:

    statement = (
        select(WorkflowRunEventRecord)
        .where(WorkflowRunEventRecord.run_id == run_id)
        .order_by(WorkflowRunEventRecord.created_at.asc())
    )

    return list(db.scalars(statement).all())
