import unittest

import pandas as pd

from app.data_integration.join_engine import (
    execute_join,
    inner_join,
    left_join,
    right_join,
    full_outer_join,
)


class TestUniversalJoinEngine(unittest.TestCase):

    def setUp(self):
        self.left = pd.DataFrame({
            "customer_id": [1, 2, 3],
            "name": ["A", "B", "C"],
        })

        self.right = pd.DataFrame({
            "customer_id": [2, 3, 4],
            "city": ["Delhi", "Bhopal", "Indore"],
        })

    def test_inner_join(self):
        result = inner_join(
            self.left, self.right, "customer_id"
        )
        df = result["dataframe"]

        self.assertEqual(len(df), 2)
        self.assertEqual(df["customer_id"].tolist(), [2, 3])

    def test_left_join(self):
        result = left_join(
            self.left, self.right, "customer_id"
        )
        df = result["dataframe"]

        self.assertEqual(len(df), 3)
        self.assertTrue(df["city"].isna().any())

    def test_right_join(self):
        result = right_join(
            self.left, self.right, "customer_id"
        )
        df = result["dataframe"]

        self.assertEqual(len(df), 3)
        self.assertIn(4, df["customer_id"].tolist())

    def test_full_outer_join(self):
        result = full_outer_join(
            self.left, self.right, "customer_id"
        )
        df = result["dataframe"]

        self.assertEqual(len(df), 4)
        self.assertEqual(
            set(df["customer_id"].tolist()),
            {1, 2, 3, 4},
        )

    def test_different_join_key_names(self):
        left = pd.DataFrame({
            "customer_id": [1, 2],
            "name": ["A", "B"],
        })
        right = pd.DataFrame({
            "client_id": [1, 2],
            "city": ["Delhi", "Bhopal"],
        })

        result = execute_join(
            left,
            right,
            left_on="customer_id",
            right_on="client_id",
        )

        self.assertEqual(len(result["dataframe"]), 2)
        self.assertIn("customer_id", result["dataframe"].columns)
        self.assertIn("client_id", result["dataframe"].columns)

    def test_composite_key_join(self):
        left = pd.DataFrame({
            "customer_id": [1, 1, 2],
            "year": [2024, 2025, 2024],
            "amount": [100, 200, 300],
        })

        right = pd.DataFrame({
            "customer_id": [1, 1, 2],
            "year": [2024, 2025, 2024],
            "region": ["North", "South", "West"],
        })

        result = execute_join(
            left,
            right,
            left_on=["customer_id", "year"],
        )

        self.assertEqual(len(result["dataframe"]), 3)
        self.assertTrue(result["statistics"]["composite_key"])

    def test_column_suffixes(self):
        left = pd.DataFrame({
            "id": [1],
            "value": ["left"],
        })
        right = pd.DataFrame({
            "id": [1],
            "value": ["right"],
        })

        result = execute_join(
            left, right, "id",
            suffixes=("_source", "_target"),
        )

        self.assertIn("value_source", result["dataframe"].columns)
        self.assertIn("value_target", result["dataframe"].columns)

    def test_join_statistics(self):
        result = execute_join(
            self.left, self.right, "customer_id", how="outer"
        )

        stats = result["statistics"]

        self.assertEqual(stats["left_input_rows"], 3)
        self.assertEqual(stats["right_input_rows"], 3)
        self.assertEqual(stats["output_rows"], 4)
        self.assertEqual(stats["matched_output_rows"], 2)
        self.assertEqual(stats["left_unmatched_output_rows"], 1)
        self.assertEqual(stats["right_unmatched_output_rows"], 1)

    def test_missing_left_key_rejected(self):
        with self.assertRaises(ValueError):
            execute_join(
                self.left, self.right, "unknown"
            )

    def test_missing_right_key_rejected(self):
        with self.assertRaises(ValueError):
            execute_join(
                self.left,
                self.right,
                left_on="customer_id",
                right_on="unknown",
            )

    def test_empty_join_keys_rejected(self):
        with self.assertRaises(ValueError):
            execute_join(
                self.left, self.right, left_on=[]
            )

    def test_mismatched_composite_key_lengths_rejected(self):
        with self.assertRaises(ValueError):
            execute_join(
                self.left,
                self.right,
                left_on=["customer_id", "name"],
                right_on=["customer_id"],
            )

    def test_invalid_join_type_rejected(self):
        with self.assertRaises(ValueError):
            execute_join(
                self.left, self.right,
                "customer_id", how="cross",
            )

    def test_duplicate_input_columns_rejected(self):
        left = pd.DataFrame(
            [[1, 2]],
            columns=["id", "id"],
        )

        with self.assertRaises(ValueError):
            execute_join(left, self.right, "id")

    def test_one_to_one_validation(self):
        left = pd.DataFrame({
            "id": [1, 1],
            "value": ["A", "B"],
        })
        right = pd.DataFrame({
            "id": [1],
            "city": ["Delhi"],
        })

        with self.assertRaises(ValueError):
            execute_join(
                left, right, "id", validate="one_to_one"
            )

    def test_one_to_many_validation(self):
        left = pd.DataFrame({
            "id": [1],
            "value": ["A"],
        })
        right = pd.DataFrame({
            "id": [1, 1],
            "city": ["Delhi", "Bhopal"],
        })

        result = execute_join(
            left, right, "id", validate="one_to_many"
        )

        self.assertEqual(len(result["dataframe"]), 2)

    def test_empty_dataframe_join(self):
        left = pd.DataFrame({
            "id": pd.Series(dtype="int64"),
            "value": pd.Series(dtype="object"),
        })
        right = pd.DataFrame({
            "id": pd.Series(dtype="int64"),
            "city": pd.Series(dtype="object"),
        })

        result = execute_join(left, right, "id")

        self.assertEqual(len(result["dataframe"]), 0)
        self.assertEqual(result["statistics"]["output_rows"], 0)


if __name__ == "__main__":
    unittest.main()
