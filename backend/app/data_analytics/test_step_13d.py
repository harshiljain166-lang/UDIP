import unittest

import pandas as pd

from app.data_analytics.categorical_engine import (
    categorical_analysis,
    generate_automated_insights,
)


class TestCategoricalAnalysis(unittest.TestCase):

    def test_frequency_analysis(self):
        df = pd.DataFrame({"city": ["A", "B", "A", "A"]})
        result = categorical_analysis(df)

        city = result["categorical_columns"]["city"]

        self.assertEqual(city["unique_count"], 2)
        self.assertEqual(city["top_categories"][0]["value"], "A")
        self.assertEqual(city["top_categories"][0]["count"], 3)
        self.assertEqual(city["top_categories"][0]["percentage"], 75.0)

    def test_missing_values(self):
        df = pd.DataFrame({"city": ["A", None, "B", None]})
        result = categorical_analysis(df)

        self.assertEqual(
            result["categorical_columns"]["city"]["missing_count"], 2
        )

    def test_category_limit(self):
        df = pd.DataFrame({"category": list("AABBCCDDEE")})
        result = categorical_analysis(df, max_categories=2)

        self.assertEqual(
            len(result["categorical_columns"]["category"]["top_categories"]),
            2,
        )

    def test_other_count(self):
        df = pd.DataFrame({"category": list("AABBCCDDEE")})
        result = categorical_analysis(df, max_categories=2)

        self.assertEqual(
            result["categorical_columns"]["category"]["other_count"], 6
        )

    def test_numeric_columns_excluded(self):
        df = pd.DataFrame({
            "age": [20, 30, 40],
            "city": ["A", "B", "C"],
        })
        result = categorical_analysis(df)

        self.assertNotIn("age", result["categorical_columns"])
        self.assertIn("city", result["categorical_columns"])

    def test_boolean_columns_included(self):
        df = pd.DataFrame({"active": [True, False, True]})
        result = categorical_analysis(df)

        self.assertIn("active", result["categorical_columns"])

    def test_high_cardinality(self):
        df = pd.DataFrame({
            "code": [f"ID-{i}" for i in range(30)]
        })
        result = categorical_analysis(df)

        self.assertTrue(
            result["categorical_columns"]["code"]["is_high_cardinality"]
        )

    def test_invalid_max_categories(self):
        df = pd.DataFrame({"city": ["A", "B"]})

        with self.assertRaises(ValueError):
            categorical_analysis(df, max_categories=0)

    def test_unknown_column(self):
        df = pd.DataFrame({"city": ["A", "B"]})

        with self.assertRaises(ValueError):
            categorical_analysis(df, columns=["unknown"])

    def test_duplicate_insight(self):
        df = pd.DataFrame({
            "city": ["A", "A", "B", "B"]
        })
        result = generate_automated_insights(df)

        categories = [
            item["category"] for item in result["insights"]
        ]
        self.assertIn("duplicates", categories)

    def test_missing_value_insight(self):
        df = pd.DataFrame({"city": ["A", None, "B"]})
        result = generate_automated_insights(df)

        self.assertIn(
            "missing_values",
            [item["category"] for item in result["insights"]],
        )

    def test_constant_column_insight(self):
        df = pd.DataFrame({"status": ["active", "active", "active"]})
        result = generate_automated_insights(df)

        self.assertIn(
            "constant_column",
            [item["category"] for item in result["insights"]],
        )

    def test_dominant_category_insight(self):
        df = pd.DataFrame({
            "status": ["active"] * 19 + ["inactive"]
        })
        result = generate_automated_insights(df)

        self.assertIn(
            "category_imbalance",
            [item["category"] for item in result["insights"]],
        )

    def test_empty_dataset(self):
        df = pd.DataFrame({"city": pd.Series(dtype="object")})
        result = generate_automated_insights(df)

        self.assertGreaterEqual(result["total_insights"], 1)

    def test_empty_categorical_analysis(self):
        df = pd.DataFrame({"amount": [10, 20, 30]})
        result = categorical_analysis(df)

        self.assertEqual(result["total_columns_analyzed"], 0)


if __name__ == "__main__":
    unittest.main()
