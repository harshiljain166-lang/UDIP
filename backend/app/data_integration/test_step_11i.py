import unittest

import pandas as pd

from app.data_integration.pipeline import (
    execute_integration_pipeline,
)


class TestIntegrationPipeline(unittest.TestCase):

    def setUp(self):
        self.customers = pd.DataFrame({
            "customer_id": [1, 2, 3],
            "name": ["Asha", "Ravi", "Neha"],
        })

        self.orders = pd.DataFrame({
            "customer_id": [1, 1, 2],
            "amount": [100, 200, 300],
        })

    def test_empty_stages_returns_input(self):
        result = execute_integration_pipeline(
            {"customers": self.customers},
            [],
        )
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["dataframe"]), 3)

    def test_input_dataframe_not_modified(self):
        original = self.customers.copy(deep=True)

        execute_integration_pipeline(
            {"customers": self.customers},
            [],
        )

        pd.testing.assert_frame_equal(self.customers, original)

    def test_successful_join(self):
        result = execute_integration_pipeline(
            {
                "customers": self.customers,
                "orders": self.orders,
            },
            [{
                "operation": "join",
                "name": "customer_orders",
                "left": "customers",
                "right": "orders",
                "left_on": "customer_id",
                "how": "inner",
                "output": "joined",
            }],
        )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["dataframe"]), 3)
        self.assertEqual(
            result["final_dataset_name"], "joined"
        )

    def test_left_join(self):
        result = execute_integration_pipeline(
            {
                "customers": self.customers,
                "orders": self.orders,
            },
            [{
                "operation": "join",
                "left": "customers",
                "right": "orders",
                "left_on": "customer_id",
                "how": "left",
                "output": "joined",
            }],
        )

        self.assertEqual(len(result["dataframe"]), 4)

    def test_join_with_different_keys(self):
        orders = self.orders.rename(
            columns={"customer_id": "buyer_id"}
        )

        result = execute_integration_pipeline(
            {
                "customers": self.customers,
                "orders": orders,
            },
            [{
                "operation": "join",
                "left": "customers",
                "right": "orders",
                "left_on": "customer_id",
                "right_on": "buyer_id",
                "output": "joined",
            }],
        )

        self.assertEqual(result["status"], "completed")

    def test_join_statistics_retained(self):
        result = execute_integration_pipeline(
            {
                "customers": self.customers,
                "orders": self.orders,
            },
            [{
                "operation": "join",
                "name": "join_stage",
                "left": "customers",
                "right": "orders",
                "left_on": "customer_id",
                "output": "joined",
            }],
        )

        stage = result["execution_report"]["stages"][0]
        self.assertEqual(stage["status"], "completed")
        self.assertEqual(stage["statistics"]["join_type"], "inner")

    def test_concatenation(self):
        second = pd.DataFrame({
            "customer_id": [4],
            "name": ["Karan"],
        })

        result = execute_integration_pipeline(
            {
                "first": self.customers,
                "second": second,
            },
            [{
                "operation": "concatenate",
                "datasets": ["first", "second"],
                "output": "combined",
            }],
        )

        self.assertEqual(len(result["dataframe"]), 4)

    def test_concatenation_with_deduplication(self):
        duplicate = pd.DataFrame({
            "customer_id": [1],
            "name": ["Asha"],
        })

        result = execute_integration_pipeline(
            {
                "first": self.customers,
                "second": duplicate,
            },
            [{
                "operation": "concatenate",
                "datasets": ["first", "second"],
                "deduplicate": True,
                "output": "combined",
            }],
        )

        self.assertEqual(len(result["dataframe"]), 3)

    def test_normalization(self):
        source = pd.DataFrame({
            "cust_id": [1, 2],
            "full_name": ["Asha", "Ravi"],
        })

        result = execute_integration_pipeline(
            {"source": source},
            [{
                "operation": "normalize",
                "dataset": "source",
                "output": "normalized",
                "mapping": [
                    {
                        "source_column": "cust_id",
                        "target_column": "customer_id",
                    },
                    {
                        "source_column": "full_name",
                        "target_column": "name",
                    },
                ],
                "target_schema": [
                    {"name": "customer_id", "data_type": "integer"},
                    {"name": "name", "data_type": "string"},
                ],
            }],
        )

        self.assertEqual(
            list(result["dataframe"].columns),
            ["customer_id", "name"],
        )

    def test_entity_resolution_report(self):
        source = pd.DataFrame({
            "name": ["Asha", "Asha"],
            "city": ["Delhi", "Delhi"],
        })

        result = execute_integration_pipeline(
            {"source": source},
            [{
                "operation": "entity_resolution",
                "dataset": "source",
                "fields": ["name", "city"],
                "report_name": "duplicates",
            }],
        )

        self.assertEqual(result["status"], "completed")
        self.assertIn("duplicates", result["reports"])
        self.assertEqual(
            result["reports"]["duplicates"]["summary"][
                "exact_duplicate_group_count"
            ],
            1,
        )

    def test_conflict_detection_report(self):
        source = pd.DataFrame({
            "id": [1, 1],
            "city": ["Delhi", "Mumbai"],
        })

        result = execute_integration_pipeline(
            {"source": source},
            [{
                "operation": "detect_conflicts",
                "dataset": "source",
                "entity_keys": ["id"],
                "fields": ["city"],
            }],
        )

        report = result["reports"]["stage_1_report"]
        self.assertEqual(report["statistics"]["conflict_count"], 1)

    def test_conflict_resolution(self):
        source = pd.DataFrame({
            "id": [1, 1],
            "city": ["Delhi", "Mumbai"],
        })

        result = execute_integration_pipeline(
            {"source": source},
            [{
                "operation": "resolve_conflicts",
                "dataset": "source",
                "entity_keys": ["id"],
                "fields": ["city"],
                "strategy": "manual",
                "output": "resolved",
            }],
        )

        self.assertEqual(len(result["dataframe"]), 1)
        self.assertTrue(pd.isna(result["dataframe"].loc[0, "city"]))
        self.assertIn("stage_1_audit", result["reports"])

    def test_multiple_stages_use_previous_output(self):
        result = execute_integration_pipeline(
            {
                "customers": self.customers,
                "orders": self.orders,
            },
            [
                {
                    "operation": "join",
                    "left": "customers",
                    "right": "orders",
                    "left_on": "customer_id",
                    "output": "joined",
                },
                {
                    "operation": "concatenate",
                    "datasets": ["joined", "joined"],
                    "output": "duplicated",
                },
            ],
        )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["dataframe"]), 6)
        self.assertEqual(
            result["execution_report"]["completed_stages"], 2
        )

    def test_pipeline_stops_after_failed_stage(self):
        result = execute_integration_pipeline(
            {"customers": self.customers},
            [
                {
                    "operation": "join",
                    "left": "customers",
                    "right": "missing",
                    "left_on": "customer_id",
                    "output": "joined",
                },
                {
                    "operation": "concatenate",
                    "datasets": ["customers", "customers"],
                    "output": "combined",
                },
            ],
        )

        self.assertEqual(result["status"], "failed")
        self.assertEqual(
            result["execution_report"]["completed_stages"], 0
        )
        self.assertEqual(
            len(result["execution_report"]["stages"]), 1
        )

    def test_unknown_operation_fails_safely(self):
        result = execute_integration_pipeline(
            {"customers": self.customers},
            [{"operation": "unknown"}],
        )

        self.assertEqual(result["status"], "failed")

    def test_missing_output_name_fails(self):
        result = execute_integration_pipeline(
            {
                "customers": self.customers,
                "orders": self.orders,
            },
            [{
                "operation": "join",
                "left": "customers",
                "right": "orders",
                "left_on": "customer_id",
            }],
        )

        self.assertEqual(result["status"], "failed")

    def test_missing_dataset_fails(self):
        result = execute_integration_pipeline(
            {"customers": self.customers},
            [{
                "operation": "entity_resolution",
                "dataset": "missing",
                "fields": ["name"],
            }],
        )

        self.assertEqual(result["status"], "failed")

    def test_duplicate_stage_names_rejected(self):
        result = execute_integration_pipeline(
            {"customers": self.customers},
            [
                {
                    "operation": "entity_resolution",
                    "name": "analysis",
                    "dataset": "customers",
                    "fields": ["name"],
                },
                {
                    "operation": "entity_resolution",
                    "name": "analysis",
                    "dataset": "customers",
                    "fields": ["name"],
                },
            ],
        )

        self.assertEqual(result["status"], "failed")
        self.assertEqual(
            result["execution_report"]["completed_stages"], 1
        )

    def test_final_dataset_selection(self):
        result = execute_integration_pipeline(
            {
                "customers": self.customers,
                "orders": self.orders,
            },
            [{
                "operation": "join",
                "left": "customers",
                "right": "orders",
                "left_on": "customer_id",
                "output": "joined",
            }],
            final_dataset="customers",
        )

        self.assertEqual(
            result["final_dataset_name"], "customers"
        )
        self.assertEqual(len(result["dataframe"]), 3)

    def test_invalid_input_collection(self):
        with self.assertRaises(ValueError):
            execute_integration_pipeline({}, [])

    def test_invalid_input_dataframe(self):
        with self.assertRaises(TypeError):
            execute_integration_pipeline(
                {"customers": ["not", "a", "dataframe"]},
                [],
            )

    def test_invalid_stages_type(self):
        with self.assertRaises(TypeError):
            execute_integration_pipeline(
                {"customers": self.customers},
                "not a list",
            )

    def test_failed_stage_preserves_original_inputs(self):
        original = self.customers.copy(deep=True)

        execute_integration_pipeline(
            {"customers": self.customers},
            [{
                "operation": "normalize",
                "dataset": "customers",
                "output": "normalized",
                "mapping": [],
                "target_schema": [
                    {"name": "missing_column", "nullable": False}
                ],
            }],
        )

        pd.testing.assert_frame_equal(self.customers, original)


if __name__ == "__main__":
    unittest.main()
