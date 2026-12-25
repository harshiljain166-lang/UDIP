import unittest

import pandas as pd

from app.data_analytics.profiler import (
    infer_semantic_type,
    profile_column,
    profile_dataframe,
)


class TestAnalyticsProfiler(unittest.TestCase):

    def setUp(self):
        self.df = pd.DataFrame({
            "customer_id": [1, 2, 3, 4, 4],
            "age": [20, 30, 40, None, None],
            "city": ["Bhopal", "Indore", "Bhopal", "Delhi", "Delhi"],
            "active": [True, False, True, True, True],
        })

    def test_dataset_dimensions(self):
        result = profile_dataframe(self.df)
        self.assertEqual(result["overview"]["row_count"], 5)
        self.assertEqual(result["overview"]["column_count"], 4)

    def test_duplicate_rows(self):
        result = profile_dataframe(self.df)
        self.assertEqual(
            result["overview"]["duplicate_row_count"], 1
        )

    def test_numeric_statistics(self):
        result = profile_column(self.df["age"])
        stats = result["statistics"]

        self.assertEqual(stats["mean"], 30)
        self.assertEqual(stats["median"], 30)
        self.assertEqual(stats["min"], 20)
        self.assertEqual(stats["max"], 40)

    def test_missing_values(self):
        result = profile_column(self.df["age"])
        self.assertEqual(result["missing_count"], 2)
        self.assertEqual(result["missing_percentage"], 40)

    def test_categorical_frequencies(self):
        result = profile_column(self.df["city"])
        frequencies = result["categorical_analysis"]["top_values"]

        self.assertEqual(frequencies[0]["value"], "Bhopal")
        self.assertEqual(frequencies[0]["count"], 2)

    def test_identifier_detection(self):
        self.assertEqual(
            infer_semantic_type(self.df["customer_id"]),
            "identifier",
        )

    def test_boolean_detection(self):
        self.assertEqual(
            infer_semantic_type(self.df["active"]),
            "boolean",
        )

    def test_empty_dataframe(self):
        result = profile_dataframe(pd.DataFrame())
        self.assertEqual(result["overview"]["row_count"], 0)
        self.assertEqual(result["overview"]["column_count"], 0)

    def test_empty_column(self):
        result = profile_column(
            pd.Series([None, None], name="empty")
        )
        self.assertEqual(result["missing_count"], 2)
        self.assertEqual(result["semantic_type"], "empty")

    def test_category_limit_validation(self):
        with self.assertRaises(ValueError):
            profile_dataframe(self.df, max_categories=101)

    def test_invalid_input(self):
        with self.assertRaises(TypeError):
            profile_dataframe([1, 2, 3])

    def test_json_compatible_output(self):
        import json

        result = profile_dataframe(self.df)
        encoded = json.dumps(result, allow_nan=False)
        self.assertIsInstance(encoded, str)


if __name__ == "__main__":
    unittest.main()
