import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from app.data_integration.schema_discovery import (
    discover_file_schema,
    normalize_data_type,
)
from app.data_integration.schema_matching import (
    normalize_column_name,
    calculate_name_similarity,
    calculate_match_confidence,
    match_schemas,
)


class TestSchemaDiscovery(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_csv_schema_discovery(self):
        path = self.root / "customers.csv"

        pd.DataFrame({
            "customer_id": [1, 2, 3],
            "name": ["A", "B", "C"],
            "age": [20, None, 30],
        }).to_csv(path, index=False)

        result = discover_file_schema(path)

        self.assertEqual(result["format"], "csv")
        self.assertEqual(result["dataset_count"], 1)

        columns = result["datasets"][0]["columns"]
        names = [column["name"] for column in columns]

        self.assertIn("customer_id", names)
        self.assertIn("name", names)
        self.assertIn("age", names)

    def test_csv_nullable_column(self):
        path = self.root / "nullable.csv"

        pd.DataFrame({
            "age": [20, None, 30]
        }).to_csv(path, index=False)

        result = discover_file_schema(path)
        column = result["datasets"][0]["columns"][0]

        self.assertTrue(column["nullable"])
        self.assertEqual(column["missing_values"], 1)

    def test_excel_sheet_discovery(self):
        path = self.root / "workbook.xlsx"

        with pd.ExcelWriter(path) as writer:
            pd.DataFrame({
                "customer_id": [1, 2]
            }).to_excel(
                writer,
                sheet_name="Customers",
                index=False
            )

            pd.DataFrame({
                "order_id": [10, 20]
            }).to_excel(
                writer,
                sheet_name="Orders",
                index=False
            )

        result = discover_file_schema(path)

        self.assertEqual(result["format"], "excel")
        self.assertEqual(result["dataset_count"], 2)

        sheet_names = [
            dataset["sheet_name"]
            for dataset in result["datasets"]
        ]

        self.assertEqual(
            sheet_names,
            ["Customers", "Orders"]
        )

    def test_nested_json_schema(self):
        path = self.root / "customers.json"

        records = [
            {"customer": {"id": 1, "name": "A"}},
            {"customer": {"id": 2, "name": "B"}},
        ]

        path.write_text(
            json.dumps(records),
            encoding="utf-8"
        )

        result = discover_file_schema(path)

        columns = result["datasets"][0]["columns"]
        names = [column["name"] for column in columns]

        self.assertIn("customer.id", names)
        self.assertIn("customer.name", names)

    def test_non_tabular_json_rejected(self):
        path = self.root / "values.json"
        path.write_text(
            json.dumps([1, 2, 3]),
            encoding="utf-8"
        )

        with self.assertRaises(ValueError):
            discover_file_schema(path)

    def test_missing_file_rejected(self):
        with self.assertRaises(FileNotFoundError):
            discover_file_schema(self.root / "missing.csv")

    def test_unsupported_text_file_rejected(self):
        path = self.root / "notes.txt"
        path.write_text("plain text", encoding="utf-8")

        with self.assertRaises(ValueError):
            discover_file_schema(path)

    def test_data_type_normalization(self):
        self.assertEqual(normalize_data_type("int64"), "integer")
        self.assertEqual(normalize_data_type("float64"), "number")
        self.assertEqual(normalize_data_type("bool"), "boolean")
        self.assertEqual(normalize_data_type("object"), "string")


class TestSchemaMatching(unittest.TestCase):

    def test_column_name_normalization(self):
        self.assertEqual(
            normalize_column_name("Customer_ID"),
            "customerid"
        )

    def test_exact_name_similarity(self):
        self.assertEqual(
            calculate_name_similarity(
                "customer_id",
                "customer_id"
            ),
            1.0
        )

    def test_normalized_name_similarity(self):
        self.assertEqual(
            calculate_name_similarity(
                "Customer ID",
                "customer_id"
            ),
            1.0
        )

    def test_type_compatible_match(self):
        result = calculate_match_confidence(
            {"name": "customer_id", "data_type": "integer"},
            {"name": "customer_id", "data_type": "number"},
        )

        self.assertTrue(result["type_compatible"])
        self.assertEqual(result["confidence"], 1.0)

    def test_incompatible_types(self):
        result = calculate_match_confidence(
            {"name": "customer_id", "data_type": "integer"},
            {"name": "customer_id", "data_type": "string"},
        )

        self.assertFalse(result["type_compatible"])
        self.assertEqual(result["confidence"], 0.85)

    def test_schema_matching(self):
        sources = [
            {
                "source_file_id": 1,
                "filename": "customers.csv",
                "columns": [
                    {"name": "customer_id", "data_type": "integer"},
                    {"name": "customer_name", "data_type": "string"},
                ],
            },
            {
                "source_file_id": 2,
                "filename": "orders.csv",
                "columns": [
                    {"name": "customer_id", "data_type": "integer"},
                    {"name": "order_id", "data_type": "integer"},
                ],
            },
        ]

        result = match_schemas(sources)

        self.assertEqual(result["status"], "completed")
        self.assertGreaterEqual(result["match_count"], 1)

        best_match = result["matches"][0]

        self.assertEqual(
            best_match["source_a"]["column"],
            "customer_id"
        )
        self.assertEqual(
            best_match["source_b"]["column"],
            "customer_id"
        )
        self.assertEqual(best_match["confidence"], 1.0)

    def test_minimum_confidence_validation(self):
        with self.assertRaises(ValueError):
            match_schemas([], minimum_confidence=1.5)

    def test_two_sources_required(self):
        with self.assertRaises(ValueError):
            match_schemas([
                {
                    "source_file_id": 1,
                    "filename": "one.csv",
                    "columns": [],
                }
            ])


if __name__ == "__main__":
    unittest.main(verbosity=2)
