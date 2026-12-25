import unittest
import pandas as pd

from app.data_integration.column_mapping import (
    generate_column_mapping,
    validate_column_mapping,
)
from app.data_integration.normalization import (
    apply_column_mapping,
    normalize_dataframe,
)


class TestColumnMapping(unittest.TestCase):

    def setUp(self):
        self.source = [
            {"name": "customer_id", "data_type": "integer"},
            {"name": "full_name", "data_type": "string"},
            {"name": "age", "data_type": "integer"},
        ]
        self.target = [
            {"name": "customer_id", "data_type": "integer"},
            {"name": "name", "data_type": "string"},
            {"name": "age", "data_type": "integer"},
        ]

    def test_exact_column_mapping(self):
        result = generate_column_mapping(self.source, self.target)
        mapped = {item["source_column"]: item["target_column"] for item in result}
        self.assertEqual(mapped["customer_id"], "customer_id")
        self.assertEqual(mapped["age"], "age")

    def test_automatic_similar_name_mapping(self):
        result = generate_column_mapping(self.source, self.target)
        mapped = {item["source_column"]: item["target_column"] for item in result}
        self.assertEqual(mapped["full_name"], "name")

    def test_explicit_mapping(self):
        result = generate_column_mapping(
            self.source,
            self.target,
            explicit_mappings={"full_name": "name"},
        )
        item = next(x for x in result if x["source_column"] == "full_name")
        self.assertEqual(item["method"], "explicit")

    def test_invalid_explicit_source(self):
        with self.assertRaises(ValueError):
            generate_column_mapping(
                self.source, self.target,
                explicit_mappings={"unknown": "name"},
            )

    def test_invalid_explicit_target(self):
        with self.assertRaises(ValueError):
            generate_column_mapping(
                self.source, self.target,
                explicit_mappings={"full_name": "unknown"},
            )

    def test_duplicate_explicit_target_rejected(self):
        with self.assertRaises(ValueError):
            generate_column_mapping(
                self.source, self.target,
                explicit_mappings={
                    "full_name": "name",
                    "age": "name",
                },
            )

    def test_invalid_confidence_threshold(self):
        with self.assertRaises(ValueError):
            generate_column_mapping(self.source, self.target, 1.5)

    def test_mapping_validation(self):
        result = validate_column_mapping(
            [{"source_column": "age", "target_column": "age"}],
            self.source,
            self.target,
        )
        self.assertTrue(result["valid"])
        self.assertIn("full_name", result["unmapped_sources"])

    def test_invalid_mapping_detected(self):
        result = validate_column_mapping(
            [{"source_column": "missing", "target_column": "name"}],
            self.source,
            self.target,
        )
        self.assertFalse(result["valid"])


class TestNormalization(unittest.TestCase):

    def setUp(self):
        self.data = pd.DataFrame({
            "customer_id": ["1", "2", "3"],
            "full_name": ["A", "B", "C"],
            "age": ["20", "30", "40"],
            "unused": ["x", "y", "z"],
        })
        self.mapping = [
            {"source_column": "customer_id", "target_column": "customer_id"},
            {"source_column": "full_name", "target_column": "name"},
            {"source_column": "age", "target_column": "age"},
        ]

    def test_column_renaming(self):
        result = apply_column_mapping(self.data, self.mapping)
        self.assertEqual(
            list(result.columns),
            ["customer_id", "name", "age"],
        )

    def test_unmapped_columns_preserved(self):
        result = apply_column_mapping(
            self.data, self.mapping, include_unmapped=True
        )
        self.assertIn("unused", result.columns)

    def test_type_normalization(self):
        result = normalize_dataframe(
            self.data,
            self.mapping,
            target_schema=[
                {"name": "customer_id", "data_type": "integer"},
                {"name": "name", "data_type": "string"},
                {"name": "age", "data_type": "integer"},
            ],
        )
        self.assertEqual(str(result["age"].dtype), "Int64")
        self.assertEqual(result.loc[0, "age"], 20)

    def test_missing_target_column_added(self):
        result = normalize_dataframe(
            self.data,
            self.mapping,
            target_schema=[
                {"name": "customer_id", "data_type": "integer"},
                {"name": "name", "data_type": "string"},
                {"name": "age", "data_type": "integer"},
                {"name": "email", "data_type": "string"},
            ],
        )
        self.assertIn("email", result.columns)
        self.assertTrue(result["email"].isna().all())

    def test_missing_target_column_error_policy(self):
        with self.assertRaises(ValueError):
            normalize_dataframe(
                self.data,
                self.mapping,
                target_schema=[{"name": "email", "data_type": "string"}],
                missing_column_policy="error",
            )

    def test_invalid_integer_conversion(self):
        bad_data = self.data.copy()
        bad_data["age"] = ["20", "not-a-number", "40"]
        with self.assertRaises((ValueError, TypeError)):
            normalize_dataframe(
                bad_data,
                self.mapping,
                target_schema=[{"name": "age", "data_type": "integer"}],
            )

    def test_boolean_conversion(self):
        data = pd.DataFrame({"active": ["yes", "no", "true"]})
        mapping = [{"source_column": "active", "target_column": "active"}]
        result = normalize_dataframe(
            data, mapping,
            target_schema=[{"name": "active", "data_type": "boolean"}],
        )
        self.assertEqual(str(result["active"].dtype), "boolean")
        self.assertTrue(bool(result.loc[0, "active"]))
        self.assertFalse(bool(result.loc[1, "active"]))

    def test_non_nullable_column_rejected(self):
        data = pd.DataFrame({"name": ["A", None]})
        mapping = [{"source_column": "name", "target_column": "name"}]
        with self.assertRaises(ValueError):
            normalize_dataframe(
                data, mapping,
                target_schema=[
                    {"name": "name", "data_type": "string", "nullable": False}
                ],
            )

    def test_invalid_policy_rejected(self):
        with self.assertRaises(ValueError):
            normalize_dataframe(
                self.data, self.mapping,
                missing_column_policy="ignore",
            )


if __name__ == "__main__":
    unittest.main()
