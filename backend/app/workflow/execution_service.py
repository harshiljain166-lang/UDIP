import json
from datetime import datetime, timezone
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.workflow import repository as repo
from app.workflow.database_models import utc_now
from app.workflow.graph_validator import (
    WorkflowValidationError,
    validate_workflow_graph,
)


TaskHandler = Callable[
    [Session, dict[str, Any], dict[str, Any]],
    dict[str, Any],
]


class WorkflowExecutionError(RuntimeError):
    pass


def build_task_input(
    workflow_input: dict[str, Any],
    dependency_outputs: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    return {
        "workflow_input": workflow_input,
        "dependency_outputs": dependency_outputs,
    }


def _validate_output(output: Any) -> dict[str, Any]:
    if not isinstance(output, dict):
        raise WorkflowExecutionError(
            "A workflow task handler must return a dictionary."
        )

    try:
        json.dumps(output)
    except (TypeError, ValueError) as exc:
        raise WorkflowExecutionError(
            "Task output must contain JSON-serializable values."
        ) from exc

    return output


def execute_workflow(
    db: Session,
    run_id: str,
    owner_id: int,
    handlers: dict[str, TaskHandler],
) -> dict[str, Any]:
    """
    Execute a validated workflow sequentially.

    Handler contract:
        handler(db, task_input, configuration) -> dict

    task_input contains:
        workflow_input
        dependency_outputs

    Repository operations are committed at state boundaries so that
    progress remains persisted if a later task fails.
    """

    run = repo.get_workflow_run(db, run_id, owner_id)

    if run is None:
        raise WorkflowExecutionError(
            "Workflow run not found or access denied."
        )

    if run.status != "queued":
        raise WorkflowExecutionError(
            f"Workflow run cannot execute from status '{run.status}'."
        )

    workflow = repo.get_workflow_definition(
        db,
        run.workflow_id,
        owner_id,
    )

    if workflow is None:
        raise WorkflowExecutionError(
            "Workflow definition not found or access denied."
        )

    if not workflow.is_active:
        raise WorkflowExecutionError(
            "Cannot execute an inactive workflow."
        )

    try:
        validated = validate_workflow_graph(workflow.definition)
    except WorkflowValidationError as exc:
        raise WorkflowExecutionError(str(exc)) from exc

    plan = validated["execution_plan"]
    outputs: dict[str, dict[str, Any]] = {}
    completed_nodes: list[str] = []

    # Persist task records before execution begins.
    try:
        task_records = {}

        for sequence, node in enumerate(plan):
            task = repo.create_workflow_task(
                db=db,
                run_id=run_id,
                node_id=node["node_id"],
                task_name=node["name"],
                task_type=node["task_type"],
                sequence=sequence,
                configuration=node.get("configuration", {}),
            )
            task_records[node["node_id"]] = task

        repo.update_workflow_run(
            db,
            run_id,
            {
                "status": "running",
                "started_at": utc_now(),
                "error_message": None,
                "execution_context": {
                    "execution_order": validated["execution_order"],
                    "completed_nodes": [],
                },
            },
            owner_id,
        )

        repo.create_workflow_event(
            db,
            run_id,
            "workflow_started",
            "Workflow execution started.",
            details={
                "node_count": len(plan),
                "execution_order": validated["execution_order"],
            },
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    workflow_input = run.input_data or {}

    # Execute tasks in topological order.
    for node in plan:
        node_id = node["node_id"]
        task = task_records[node_id]
        configuration = node.get("configuration", {})

        dependencies = node.get("depends_on", [])

        dependency_outputs = {
            dependency: outputs[dependency]
            for dependency in dependencies
        }

        task_input = build_task_input(
            workflow_input,
            dependency_outputs,
        )

        handler = handlers.get(node["task_type"])

        max_retries = configuration.get("retry_attempts", 0)

        if (
            not isinstance(max_retries, int)
            or isinstance(max_retries, bool)
            or max_retries < 0
            or max_retries > 3
        ):
            error_message = (
                f"Invalid retry_attempts for node '{node_id}'. "
                "Allowed range is 0 to 3."
            )

            repo.update_workflow_task(
                db,
                task.id,
                {
                    "status": "failed",
                    "error_message": error_message,
                    "completed_at": utc_now(),
                },
            )

            repo.update_workflow_run(
                db,
                run_id,
                {
                    "status": "failed",
                    "error_message": error_message,
                    "completed_at": utc_now(),
                    "result_data": {
                        "completed_nodes": completed_nodes,
                        "failed_node": node_id,
                        "outputs": outputs,
                    },
                },
                owner_id,
            )

            repo.create_workflow_event(
                db,
                run_id,
                "task_failed",
                error_message,
                task_id=task.id,
                details={"node_id": node_id},
            )

            db.commit()

            return {
                "status": "failed",
                "run_id": run_id,
                "failed_node": node_id,
                "completed_nodes": completed_nodes,
                "outputs": outputs,
                "error": error_message,
            }

        if handler is None:
            max_retries = 0

        attempt = 0
        task_output = None
        task_error = None

        while attempt <= max_retries:
            attempt += 1

            try:
                repo.update_workflow_task(
                    db,
                    task.id,
                    {
                        "status": "running",
                        "attempt": attempt,
                        "started_at": utc_now(),
                        "error_message": None,
                    },
                )

                repo.create_workflow_event(
                    db,
                    run_id,
                    "task_started",
                    f"Task '{node_id}' started.",
                    task_id=task.id,
                    details={
                        "node_id": node_id,
                        "attempt": attempt,
                    },
                )

                db.commit()

                if handler is None:
                    raise WorkflowExecutionError(
                        f"No handler registered for task type "
                        f"'{node['task_type']}'."
                    )

                task_output = handler(
                    db,
                    task_input,
                    configuration,
                )

                task_output = _validate_output(task_output)

                # Persist successful task output.
                repo.update_workflow_task(
                    db,
                    task.id,
                    {
                        "status": "completed",
                        "attempt": attempt,
                        "output_data": task_output,
                        "error_message": None,
                        "completed_at": utc_now(),
                    },
                )

                outputs[node_id] = task_output
                completed_nodes.append(node_id)

                repo.update_workflow_run(
                    db,
                    run_id,
                    {
                        "execution_context": {
                            "execution_order": validated[
                                "execution_order"
                            ],
                            "completed_nodes": completed_nodes,
                            "outputs": outputs,
                        },
                    },
                    owner_id,
                )

                repo.create_workflow_event(
                    db,
                    run_id,
                    "task_completed",
                    f"Task '{node_id}' completed.",
                    task_id=task.id,
                    details={
                        "node_id": node_id,
                        "attempt": attempt,
                    },
                )

                db.commit()

                task_error = None
                break

            except Exception as exc:
                db.rollback()

                task_error = str(exc)

                if attempt <= max_retries:
                    repo.update_workflow_task(
                        db,
                        task.id,
                        {
                            "status": "pending",
                            "attempt": attempt,
                            "error_message": task_error,
                        },
                    )

                    repo.create_workflow_event(
                        db,
                        run_id,
                        "task_retry",
                        f"Task '{node_id}' failed; retry scheduled.",
                        task_id=task.id,
                        details={
                            "node_id": node_id,
                            "attempt": attempt,
                            "error": task_error,
                        },
                    )

                    db.commit()

        # All attempts failed.
        if task_error is not None:
            error_message = (
                f"Task '{node_id}' failed after {attempt} attempt(s): "
                f"{task_error}"
            )

            repo.update_workflow_task(
                db,
                task.id,
                {
                    "status": "failed",
                    "attempt": attempt,
                    "error_message": task_error,
                    "completed_at": utc_now(),
                },
            )

            repo.update_workflow_run(
                db,
                run_id,
                {
                    "status": "failed",
                    "error_message": error_message,
                    "completed_at": utc_now(),
                    "result_data": {
                        "completed_nodes": completed_nodes,
                        "failed_node": node_id,
                        "outputs": outputs,
                    },
                },
                owner_id,
            )

            repo.create_workflow_event(
                db,
                run_id,
                "workflow_failed",
                error_message,
                task_id=task.id,
                details={
                    "failed_node": node_id,
                    "completed_nodes": completed_nodes,
                },
            )

            db.commit()

            return {
                "status": "failed",
                "run_id": run_id,
                "failed_node": node_id,
                "completed_nodes": completed_nodes,
                "outputs": outputs,
                "error": error_message,
            }

    # All tasks completed successfully.
    result_data = {
        "completed_nodes": completed_nodes,
        "execution_order": validated["execution_order"],
        "outputs": outputs,
    }

    repo.update_workflow_run(
        db,
        run_id,
        {
            "status": "completed",
            "result_data": result_data,
            "error_message": None,
            "completed_at": utc_now(),
        },
        owner_id,
    )

    repo.create_workflow_event(
        db,
        run_id,
        "workflow_completed",
        "Workflow execution completed successfully.",
        details={
            "completed_nodes": completed_nodes,
        },
    )

    db.commit()

    return {
        "status": "completed",
        "run_id": run_id,
        "completed_nodes": completed_nodes,
        "outputs": outputs,
        "result": result_data,
    }
