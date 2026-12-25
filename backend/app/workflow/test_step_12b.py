import unittest

from app.workflow.graph_validator import (
    WorkflowValidationError,
    validate_workflow_graph,
)


def make_workflow(nodes):
    return {
        "name": "Test Workflow",
        "description": "Workflow graph validation test",
        "nodes": nodes,
    }


def node(node_id, depends_on=None):
    return {
        "node_id": node_id,
        "name": f"Task {node_id}",
        "task_type": "data_processing",
        "configuration": {},
        "depends_on": depends_on or [],
    }


class TestWorkflowGraphValidation(unittest.TestCase):

    def test_simple_sequential_workflow(self):
        definition = make_workflow([
            node("ingestion"),
            node("cleaning", ["ingestion"]),
            node("integration", ["cleaning"]),
        ])

        result = validate_workflow_graph(definition)

        self.assertTrue(result["valid"])
        self.assertEqual(
            result["execution_order"],
            ["ingestion", "cleaning", "integration"],
        )

    def test_parallel_branches(self):
        definition = make_workflow([
            node("source"),
            node("cleaning", ["source"]),
            node("quality", ["source"]),
            node("final", ["cleaning", "quality"]),
        ])

        result = validate_workflow_graph(definition)

        self.assertEqual(result["execution_order"][0], "source")
        self.assertEqual(result["execution_order"][-1], "final")
        self.assertEqual(len(result["execution_order"]), 4)

    def test_unknown_dependency(self):
        definition = make_workflow([
            node("cleaning", ["missing"]),
        ])

        with self.assertRaises(WorkflowValidationError):
            validate_workflow_graph(definition)

    def test_duplicate_node_id(self):
        definition = make_workflow([
            node("ingestion"),
            node("ingestion"),
        ])

        with self.assertRaises(WorkflowValidationError):
            validate_workflow_graph(definition)

    def test_self_dependency(self):
        definition = make_workflow([
            node("ingestion", ["ingestion"]),
        ])

        with self.assertRaises(WorkflowValidationError):
            validate_workflow_graph(definition)

    def test_circular_dependency(self):
        definition = make_workflow([
            node("a", ["c"]),
            node("b", ["a"]),
            node("c", ["b"]),
        ])

        with self.assertRaises(WorkflowValidationError):
            validate_workflow_graph(definition)

    def test_duplicate_dependency(self):
        definition = make_workflow([
            node("source"),
            node("cleaning", ["source", "source"]),
        ])

        with self.assertRaises(WorkflowValidationError):
            validate_workflow_graph(definition)

    def test_empty_nodes_rejected(self):
        definition = make_workflow([])

        with self.assertRaises(WorkflowValidationError):
            validate_workflow_graph(definition)

    def test_dict_and_execution_plan(self):
        definition = make_workflow([
            node("a"),
            node("b", ["a"]),
        ])

        result = validate_workflow_graph(definition)

        self.assertEqual(result["node_count"], 2)
        self.assertEqual(len(result["execution_plan"]), 2)
        self.assertEqual(
            result["execution_plan"][0]["node_id"],
            "a",
        )

    def test_extra_fields_rejected(self):
        definition = make_workflow([
            {
                **node("a"),
                "unexpected": "value",
            }
        ])

        with self.assertRaises(WorkflowValidationError):
            validate_workflow_graph(definition)


if __name__ == "__main__":
    unittest.main(verbosity=2)
