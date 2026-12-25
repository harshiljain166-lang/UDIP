import unittest

import pandas as pd

from app.data_integration.concatenation import (
    concatenate_datasets,
    union_all,
    union_distinct,
    merge_datasets,
)


class TestDatasetConcatenation(unittest.TestCase):

    def setUp(self):
        self.first = pd.DataFrame({
            "id": [1, 2],
            "name": ["A", "B"],
        })

        self.second = pd.DataFrame({
            "id": [3, 4],
            "name": ["C", "D"],
        })

    def test_basic_concatenation(self):
        result = concatenate_datasets([self.first, self.second])
        self.assertEqual(len(result["dataframe"]), 4)

    def test_union_all_preserves_duplicates(self):
        first = pd.DataFrame({"id": [1, 2]})
        second = pd.DataFrame({"id": [2, 3]})

        result = union_all([first, second])
        self.assertEqual(len(result["dataframe"]), 4)

    def test_union_distinct_removes_duplicates(self):
        first = pd.DataFrame({"id": [1, 2]})
        second = pd.DataFrame({"id": [2, 3]})

        result = union_distinct([first, second])
        self.assertEqual(len(result["dataframe"]), 3)

    def test_union_schema_alignment(self):
        first = pd.DataFrame({
            "id": [1],
            "name": ["A"],
        })
        second = pd.DataFrame({
            "id": [2],
            "city": ["Delhi"],
        })

        result = concatenate_datasets([first, second])
        df = result["dataframe"]

        self.assertEqual(
            list(df.columns),
            ["id", "name", "city"],
        )
        self.assertTrue(pd.isna(df.loc[1, "name"]))

    def test_different_column_order(self):
        first = pd.DataFrame({
            "id": [1],
            "name": ["A"],
        })
        second = pd.DataFrame({
            "name": ["B"],
            "id": [2],
        })

        result = concatenate_datasets([first, second])

        self.assertEqual(
            result["dataframe"].columns.tolist(),
            ["id", "name"],
        )
        self.assertEqual(result["dataframe"].loc[1, "id"], 2)

    def test_strict_schema_policy(self):
        result = concatenate_datasets(
            [self.first, self.second],
            schema_policy="strict",
        )
        self.assertEqual(len(result["dataframe"]), 4)

    def test_strict_schema_mismatch_rejected(self):
        different = pd.DataFrame({"id": [3]})

        with self.assertRaises(ValueError):
            concatenate_datasets(
                [self.first, different],
                schema_policy="strict",
            )

    def test_intersection_schema_policy(self):
        first = pd.DataFrame({
            "id": [1],
            "name": ["A"],
            "age": [20],
        })
        second = pd.DataFrame({
            "id": [2],
            "name": ["B"],
            "city": ["Bhopal"],
        })

        result = concatenate_datasets(
            [first, second],
            schema_policy="intersection",
        )

        self.assertEqual(
            result["dataframe"].columns.tolist(),
            ["id", "name"],
        )

    def test_intersection_with_no_common_columns(self):
        first = pd.DataFrame({"a": [1]})
        second = pd.DataFrame({"b": [2]})

        result = concatenate_datasets(
            [first, second],
            schema_policy="intersection",
        )

        self.assertEqual(len(result["dataframe"].columns), 0)
        self.assertEqual(len(result["dataframe"]), 2)

    def test_source_tracking(self):
        result = concatenate_datasets(
            [self.first, self.second],
            source_column="source",
            source_names=["customers_a", "customers_b"],
        )

        df = result["dataframe"]

        self.assertIn("source", df.columns)
        self.assertEqual(
            result["statistics"]["source_counts"]["customers_a"],
            2,
        )
        self.assertEqual(
            result["statistics"]["source_counts"]["customers_b"],
            2,
        )

    def test_deduplication_with_source_tracking(self):
        first = pd.DataFrame({"id": [1, 2]})
        second = pd.DataFrame({"id": [2, 3]})

        result = concatenate_datasets(
            [first, second],
            deduplicate=True,
            source_column="origin",
        )

        self.assertEqual(len(result["dataframe"]), 3)

    def test_subset_deduplication(self):
        first = pd.DataFrame({
            "id": [1, 2],
            "name": ["A", "B"],
        })
        second = pd.DataFrame({
            "id": [1, 3],
            "name": ["Different", "C"],
        })

        result = concatenate_datasets(
            [first, second],
            deduplicate=True,
            deduplicate_subset=["id"],
        )

        self.assertEqual(len(result["dataframe"]), 3)

    def test_invalid_subset_column_rejected(self):
        with self.assertRaises(ValueError):
            concatenate_datasets(
                [self.first, self.second],
                deduplicate=True,
                deduplicate_subset=["unknown"],
            )

    def test_single_dataset_rejected(self):
        with self.assertRaises(ValueError):
            concatenate_datasets([self.first])

    def test_empty_dataset_collection_rejected(self):
        with self.assertRaises(ValueError):
            concatenate_datasets([])

    def test_invalid_schema_policy_rejected(self):
        with self.assertRaises(ValueError):
            concatenate_datasets(
                [self.first, self.second],
                schema_policy="invalid",
            )

    def test_invalid_source_names_rejected(self):
        with self.assertRaises(ValueError):
            concatenate_datasets(
                [self.first, self.second],
                source_column="source",
                source_names=["only_one"],
            )

    def test_source_column_collision_rejected(self):
        with self.assertRaises(ValueError):
            concatenate_datasets(
                [self.first, self.second],
                source_column="id",
            )

    def test_statistics(self):
        result = concatenate_datasets(
            [self.first, self.second]
        )

        stats = result["statistics"]

        self.assertEqual(stats["dataset_count"], 2)
        self.assertEqual(stats["input_rows"], 4)
        self.assertEqual(stats["output_rows"], 4)
        self.assertEqual(stats["duplicate_rows_removed"], 0)

    def test_merge_alias(self):
        result = merge_datasets([self.first, self.second])
        self.assertEqual(len(result["dataframe"]), 4)


if __name__ == "__main__":
    unittest.main()
