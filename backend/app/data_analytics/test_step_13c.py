import unittest
import pandas as pd

from app.data_analytics.statistical_engine import (
    correlation_analysis,
    distribution_analysis,
    outlier_analysis,
)


class TestStatisticalEngine(unittest.TestCase):

    def setUp(self):
        self.df = pd.DataFrame({
            "x": [1, 2, 3, 4, 5, 100],
            "y": [2, 4, 6, 8, 10, 200],
            "z": [10, 9, 8, 7, 6, 5],
            "city": ["A", "B", "A", "B", "C", "C"],
        })

    def test_pearson_correlation(self):
        result = correlation_analysis(self.df, "pearson")
        self.assertAlmostEqual(
            result["matrix"]["x"]["y"], 1.0
        )

    def test_spearman_correlation(self):
        result = correlation_analysis(self.df, "spearman")
        self.assertAlmostEqual(
            result["matrix"]["x"]["y"], 1.0
        )

    def test_kendall_correlation(self):
        result = correlation_analysis(self.df, "kendall")
        self.assertAlmostEqual(
            result["matrix"]["x"]["y"], 1.0
        )

    def test_strong_relationships(self):
        result = correlation_analysis(self.df)
        self.assertTrue(len(result["strong_relationships"]) > 0)

    def test_insufficient_numeric_columns(self):
        result = correlation_analysis(
            self.df[["city"]]
        )
        self.assertEqual(result["strong_relationships"], [])

    def test_invalid_method(self):
        with self.assertRaises(ValueError):
            correlation_analysis(self.df, "invalid")

    def test_distribution(self):
        result = distribution_analysis(self.df, bins=5)
        self.assertEqual(result["x"]["count"], 6)
        self.assertEqual(len(result["x"]["histogram"]), 5)

    def test_empty_numeric_column(self):
        df = pd.DataFrame({"x": [None, None]})
        result = distribution_analysis(df)
        self.assertEqual(result["x"]["count"], 0)

    def test_iqr_outliers(self):
        result = outlier_analysis(self.df, method="iqr")
        self.assertEqual(result["x"]["outlier_count"], 1)

    def test_zscore_outliers(self):
        result = outlier_analysis(
            self.df,
            method="zscore",
            threshold=1.0,
        )
        self.assertGreaterEqual(result["x"]["outlier_count"], 1)

    def test_constant_column(self):
        df = pd.DataFrame({"constant": [5, 5, 5, 5]})
        result = outlier_analysis(df)
        self.assertEqual(result["constant"]["outlier_count"], 0)

    def test_invalid_threshold(self):
        with self.assertRaises(ValueError):
            outlier_analysis(self.df, threshold=0)


if __name__ == "__main__":
    unittest.main()
