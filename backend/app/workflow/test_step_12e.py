import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.workflow.handlers import (
    WorkflowHandlerError,
    get_default_workflow_handlers,
    ingestion_handler,
    interpretation_handler,
    quality_handler,
    cleaning_handler,
    integration_handler,
)


class TestWorkflowHandlers(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.NamedTemporaryFile(suffix=".csv", delete=False)
        self.temp.write(b"name,age\nA,20\n")
        self.temp.close()

        self.source = SimpleNamespace(
            id=3,
            owner_id=2,
            filename="sample.csv",
            file_path=self.temp.name,
            status="uploaded",
        )

        self.db = MagicMock()
        self.db.get.return_value = self.source

        self.task = {
            "workflow_input": {
                "owner_id": 2,
                "source_file_id": 3,
            },
            "dependency_outputs": {},
        }

    def tearDown(self):
        Path(self.temp.name).unlink(missing_ok=True)

    def test_default_handlers_registered(self):
        handlers = get_default_workflow_handlers()
        self.assertEqual(
            set(handlers),
            {"ingestion", "interpretation", "quality", "cleaning", "integration"},
        )

    def test_ingestion_handler(self):
        result = ingestion_handler(self.db, self.task, {})
        self.assertTrue(result["validated"])
        self.assertEqual(result["source_file_id"], 3)

    def test_interpretation_handler(self):
        with patch(
            "app.workflow.handlers.interpret_file",
            return_value={"columns": ["name", "age"]},
        ):
            result = interpretation_handler(self.db, self.task, {})
        self.assertEqual(result["source_file_id"], 3)
        self.assertIn("interpretation", result)

    def test_quality_handler(self):
        with patch(
            "app.workflow.handlers.load_tabular_dataframe",
            return_value=MagicMock(),
        ), patch(
            "app.workflow.handlers.generate_quality_report",
            return_value={"overall_score": 100},
        ):
            result = quality_handler(self.db, self.task, {})
        self.assertEqual(result["quality_report"]["overall_score"], 100)

    def test_cleaning_handler(self):
        fake_job = SimpleNamespace(
            id="job-1",
            result_id="result-1",
            status="completed",
        )
        fake_result = {"status": "completed"}

        with patch(
            "app.workflow.handlers.execute_cleaning_job",
            return_value=fake_result,
        ), patch(
            "app.workflow.handlers.CleaningJobRecord",
            return_value=fake_job,
        ):
            result = cleaning_handler(self.db, self.task, {})

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["result_id"], "result-1")

    def test_integration_handler(self):
        fake_job = SimpleNamespace(
            id="integration-1",
            operation="concatenate",
            status="completed",
            result_id="result-2",
        )

        with patch(
            "app.workflow.handlers.create_integration_job",
            return_value=fake_job,
        ) as create_job, patch(
            "app.workflow.handlers.execute_integration_job",
            return_value={"id": "result-2"},
        ):
            task = {
                "workflow_input": {
                    "owner_id": 2,
                    "source_file_ids": [3, 3],
                },
                "dependency_outputs": {},
            }
            result = integration_handler(
                self.db,
                task,
                {
                    "operation": "concatenate",
                    "integration_configuration": {
                        "stages": [{"type": "concatenate"}],
                        "final_dataset": "output",
                    },
                },
            )

        passed_sources = create_job.call_args.kwargs["sources"]
        self.assertEqual(passed_sources[0]["source_order"], 0)
        self.assertEqual(passed_sources[0]["source_alias"], "source_1")
        self.assertEqual(result["status"], "completed")

    def test_invalid_owner_rejected(self):
        task = {"workflow_input": {"owner_id": "2", "source_file_id": 3}}
        with self.assertRaises(WorkflowHandlerError):
            ingestion_handler(self.db, task, {})

    def test_unauthorized_source_rejected(self):
        self.source.owner_id = 99
        with self.assertRaises(WorkflowHandlerError):
            ingestion_handler(self.db, self.task, {})

    def test_missing_source_rejected(self):
        self.db.get.return_value = None
        with self.assertRaises(WorkflowHandlerError):
            ingestion_handler(self.db, self.task, {})

    def test_invalid_integration_sources_rejected(self):
        with self.assertRaises(WorkflowHandlerError):
            integration_handler(
                self.db,
                self.task,
                {"operation": "join", "sources": [3]},
            )

    def test_invalid_integration_operation_rejected(self):
        task = {
            "workflow_input": {
                "owner_id": 2,
                "source_file_ids": [3, 3],
            },
            "dependency_outputs": {},
        }
        with self.assertRaises(WorkflowHandlerError):
            integration_handler(
                self.db,
                task,
                {"operation": "invalid"},
            )


if __name__ == "__main__":
    unittest.main()
