import unittest

import pandas as pd

from app.data_analytics.report_engine import (
    DEFAULT_SECTIONS,
    generate_analytics_report,
)


class TestAnalyticsReportEngine(unittest.TestCase):

    def setUp(self):
        self.df = pd.DataFrame({
            "customer_id": [1, 2, 3, 4, 5],
            "age": [20, 25, 30, 35, 40],
            "city": ["Bhopal", "Indore", "Bhopal", "Delhi", None],
            "amount": [100, 200, 150, 300, 250],
        })

    def test_full_report(self):
        report = generate_analytics_report(
            self.df,
            source_file_id=3,
        )

        self.assertEqual(
            report["dataset"]["rows"], 5
        )
        self.assertEqual(
            report["dataset"]["columns"], 4
        )
        self.assertEqual(
            set(report["sections"].keys()),
            set(DEFAULT_SECTIONS),
        )

    def test_source_file_id(self):
        report = generate_analytics_report(
            self.df,
            source_file_id=99,
        )

        self.assertEqual(report["source_file_id"], 99)

    def test_selected_sections(self):
        report = generate_analytics_report(
            self.df,
            request={"sections": ["overview", "missing_values"]},
        )

        self.assertEqual(
            set(report["sections"].keys()),
            {"overview", "missing_values"},
        )

    def test_statistics_section(self):
        report = generate_analytics_report(
            self.df,
            request={"sections": ["statistics"]},
        )

        self.assertIn("statistics", report["sections"])

    def test_correlation_section(self):
        report = generate_analytics_report(
            self.df,
            request={"sections": ["correlations"]},
        )

        self.assertIn("correlations", report["sections"])

    def test_distribution_section(self):
        report = generate_analytics_report(
            self.df,
            request={"sections": ["distributions"]},
        )

        self.assertIn("distributions", report["sections"])

    def test_outlier_section(self):
        report = generate_analytics_report(
            self.df,
            request={"sections": ["outlier_analysis"]},
        )

        self.assertIn("outlier_analysis", report["sections"])

    def test_categorical_section(self):
        report = generate_analytics_report(
            self.df,
            request={"sections": ["categorical_analysis"]},
        )

        self.assertIn("categorical_analysis", report["sections"])

    def test_insights_section(self):
        report = generate_analytics_report(
            self.df,
            request={"sections": ["insights"]},
        )

        self.assertIn("insights", report["sections"])

    def test_missing_value_report(self):
        report = generate_analytics_report(
            self.df,
            request={"sections": ["missing_values"]},
        )

        missing = report["sections"]["missing_values"]

        self.assertEqual(missing["total_missing_values"], 1)
        self.assertEqual(
            missing["columns"]["city"]["missing_count"], 1
        )

    def test_empty_dataframe(self):
        df = pd.DataFrame({
            "age": pd.Series(dtype="float64"),
            "city": pd.Series(dtype="object"),
        })

        report = generate_analytics_report(df)

        self.assertEqual(report["dataset"]["rows"], 0)

    def test_invalid_section(self):
        with self.assertRaises(ValueError):
            generate_analytics_report(
                self.df,
                request={"sections": ["unknown_section"]},
            )

    def test_invalid_dataframe(self):
        with self.assertRaises(TypeError):
            generate_analytics_report(None)

    def test_dict_request(self):
        report = generate_analytics_report(
            self.df,
            request={
                "sections": ["overview"],
            },
        )

        self.assertIn("overview", report["sections"])

    def test_pydantic_request(self):
        from app.data_analytics.schemas import AnalyticsRequest

        request = AnalyticsRequest(
            source_file_id=3,
            sections=["overview", "missing_values"],
        )

        report = generate_analytics_report(
            self.df,
            request=request,
            source_file_id=3,
        )

        self.assertIn("overview", report["sections"])
        self.assertIn("missing_values", report["sections"])

    def test_json_safe_output(self):
        import json

        report = generate_analytics_report(self.df)

        serialized = json.dumps(report, allow_nan=False)

        self.assertIsInstance(serialized, str)


if __name__ == "__main__":
    unittest.main()
