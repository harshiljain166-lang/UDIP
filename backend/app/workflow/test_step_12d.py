import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.workflow.execution_service import (
    WorkflowExecutionError,
    build_task_input,
    execute_workflow,
)


def make_definition():
    return {
        "name": "Test Pipeline",
        "nodes": [
            {
                "node_id": "source",
                "name": "Source",
                "task_type": "ingestion",
                "configuration": {},
                "depends_on": [],
            },
            {
                "node_id": "clean",
                "name": "Cleaning",
                "task_type": "cleaning",
                "configuration": {},
                "depends_on": ["source"],
            },
        ],
    }


class TestWorkflowExecution(unittest.TestCase):

    def setUp(self):
        self.db = MagicMock()

        self.run = SimpleNamespace(
            id="run-1",
            workflow_id="workflow-1",
            owner_id=1,
            status="queued",
            input_data={"file_id": 10},
        )

        self.workflow = SimpleNamespace(
            id="workflow-1",
            name="Test Pipeline",
            is_active=True,
            definition=make_definition(),
        )

        self.tasks = {}

        def create_task(db, run_id, node_id, task_name,
                        task_type, sequence, configuration=None):
            task = SimpleNamespace(
                id=f"task-{node_id}",
                node_id=node_id,
            )
            self.tasks[node_id] = task
            return task

        self.patches = [
            patch(
                "app.workflow.execution_service.repo.get_workflow_run",
                return_value=self.run,
            ),
            patch(
                "app.workflow.execution_service.repo.get_workflow_definition",
                return_value=self.workflow,
            ),
            patch(
                "app.workflow.execution_service.repo.create_workflow_task",
                side_effect=create_task,
            ),
            patch(
                "app.workflow.execution_service.repo.update_workflow_task",
            ),
            patch(
                "app.workflow.execution_service.repo.update_workflow_run",
            ),
            patch(
                "app.workflow.execution_service.repo.create_workflow_event",
            ),
        ]

        self.mocks = [item.start() for item in self.patches]

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()

    def test_successful_execution(self):
        observed = {}

        def ingestion(db, task_input, configuration):
            return {"file_id": task_input["workflow_input"]["file_id"]}

        def cleaning(db, task_input, configuration):
            observed.update(task_input["dependency_outputs"])
            return {"cleaned": True, "rows": 5}

        result = execute_workflow(
            self.db,
            "run-1",
            1,
            {
                "ingestion": ingestion,
                "cleaning": cleaning,
            },
        )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(
            result["completed_nodes"],
            ["source", "clean"],
        )
        self.assertEqual(observed["source"]["file_id"], 10)
        self.assertEqual(result["outputs"]["clean"]["rows"], 5)
        self.db.commit.assert_called()

    def test_missing_run_rejected(self):
        self.mocks[0].return_value = None

        with self.assertRaises(WorkflowExecutionError):
            execute_workflow(
                self.db,
                "missing",
                1,
                {},
            )

    def test_non_queued_run_rejected(self):
        self.run.status = "completed"

        with self.assertRaises(WorkflowExecutionError):
            execute_workflow(
                self.db,
                "run-1",
                1,
                {},
            )

    def test_inactive_workflow_rejected(self):
        self.workflow.is_active = False

        with self.assertRaises(WorkflowExecutionError):
            execute_workflow(
                self.db,
                "run-1",
                1,
                {},
            )

    def test_task_failure_stops_workflow(self):
        def ingestion(db, task_input, configuration):
            raise RuntimeError("Simulated ingestion failure")

        result = execute_workflow(
            self.db,
            "run-1",
            1,
            {"ingestion": ingestion},
        )

        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failed_node"], "source")
        self.assertEqual(result["completed_nodes"], [])

    def test_retry_success(self):
        attempts = {"count": 0}

        def ingestion(db, task_input, configuration):
            attempts["count"] += 1

            if attempts["count"] == 1:
                raise RuntimeError("Temporary failure")

            return {"success": True}

        self.workflow.definition["nodes"][0][
            "configuration"
        ] = {"retry_attempts": 1}

        result = execute_workflow(
            self.db,
            "run-1",
            1,
            {
                "ingestion": ingestion,
                "cleaning": lambda db, data, config: {"done": True},
            },
        )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(attempts["count"], 2)

    def test_invalid_handler_output_fails(self):
        def ingestion(db, task_input, configuration):
            return "not a dictionary"

        result = execute_workflow(
            self.db,
            "run-1",
            1,
            {"ingestion": ingestion},
        )

        self.assertEqual(result["status"], "failed")

    def test_build_task_input(self):
        result = build_task_input(
            {"file_id": 5},
            {"source": {"rows": 10}},
        )

        self.assertEqual(result["workflow_input"]["file_id"], 5)
        self.assertEqual(
            result["dependency_outputs"]["source"]["rows"],
            10,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
