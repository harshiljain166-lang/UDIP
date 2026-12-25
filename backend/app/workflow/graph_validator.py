from collections import deque
from typing import Any

from app.workflow.schemas import WorkflowDefinitionCreate


class WorkflowValidationError(ValueError):
    """Raised when a workflow graph is invalid."""


def validate_workflow_graph(
    definition: WorkflowDefinitionCreate | dict[str, Any],
) -> dict[str, Any]:
    """
    Validate workflow nodes and dependencies.

    Returns a deterministic topological execution plan.
    This function validates only; it does not execute tasks.
    """

    if isinstance(definition, dict):
        try:
            definition = WorkflowDefinitionCreate(**definition)
        except Exception as exc:
            raise WorkflowValidationError(
                f"Invalid workflow definition: {exc}"
            ) from exc

    nodes = definition.nodes

    node_by_id = {}

    for node in nodes:
        if node.node_id in node_by_id:
            raise WorkflowValidationError(
                f"Duplicate node ID: {node.node_id}"
            )
        node_by_id[node.node_id] = node

    original_position = {
        node.node_id: index
        for index, node in enumerate(nodes)
    }

    indegree = {
        node.node_id: 0
        for node in nodes
    }

    dependents = {
        node.node_id: []
        for node in nodes
    }

    for node in nodes:
        if len(node.depends_on) != len(set(node.depends_on)):
            raise WorkflowValidationError(
                f"Duplicate dependency in node: {node.node_id}"
            )

        for dependency in node.depends_on:
            if dependency not in node_by_id:
                raise WorkflowValidationError(
                    f"Node '{node.node_id}' depends on "
                    f"unknown node '{dependency}'."
                )

            if dependency == node.node_id:
                raise WorkflowValidationError(
                    f"Node '{node.node_id}' cannot depend on itself."
                )

            indegree[node.node_id] += 1
            dependents[dependency].append(node.node_id)

    ready = deque(
        node.node_id
        for node in nodes
        if indegree[node.node_id] == 0
    )

    execution_order = []

    while ready:
        current = ready.popleft()
        execution_order.append(current)

        next_nodes = sorted(
            dependents[current],
            key=lambda node_id: original_position[node_id],
        )

        for next_node in next_nodes:
            indegree[next_node] -= 1

            if indegree[next_node] == 0:
                ready.append(next_node)

    if len(execution_order) != len(nodes):
        remaining = [
            node_id
            for node_id in indegree
            if indegree[node_id] > 0
        ]

        raise WorkflowValidationError(
            "Circular dependency detected involving: "
            + ", ".join(remaining)
        )

    node_lookup = {
        node.node_id: node.model_dump()
        for node in nodes
    }

    execution_plan = [
        node_lookup[node_id]
        for node_id in execution_order
    ]

    return {
        "valid": True,
        "workflow_name": definition.name,
        "node_count": len(nodes),
        "execution_order": execution_order,
        "execution_plan": execution_plan,
        "message": "Workflow graph validated successfully.",
    }
