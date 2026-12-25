import unittest

from pydantic import ValidationError

from app.data_analytics.schemas import (
    AnalyticsRequest,
    AnalyticsExecutionResponse,
)


class TestAnalyticsSchemas(unittest.TestCase):

    def test_valid_request(self):
        request = AnalyticsRequest(source_file_id=3)

        self.assertEqual(request.source_file_id, 3)
        self.assertIn("statistics", request.sections)

    def test_custom_sections(self):
        request = AnalyticsRequest(
            source_file_id=3,
            sections=["overview", "statistics"],
        )

        self.assertEqual(len(request.sections), 2)

    def test_invalid_source_id(self):
        with self.assertRaises(ValidationError):
            AnalyticsRequest(source_file_id=0)

    def test_duplicate_sections(self):
        with self.assertRaises(ValidationError):
            AnalyticsRequest(
                source_file_id=3,
                sections=["overview", "overview"],
            )

    def test_invalid_section(self):
        with self.assertRaises(ValidationError):
            AnalyticsRequest(
                source_file_id=3,
                sections=["unknown"],
            )

    def test_duplicate_columns(self):
        with self.assertRaises(ValidationError):
            AnalyticsRequest(
                source_file_id=3,
                columns=["age", "age"],
            )

    def test_empty_columns(self):
        with self.assertRaises(ValidationError):
            AnalyticsRequest(
                source_file_id=3,
                columns=[],
            )

    def test_invalid_correlation_method(self):
        with self.assertRaises(ValidationError):
            AnalyticsRequest(
                source_file_id=3,
                correlation_method="invalid",
            )

    def test_category_limit(self):
        with self.assertRaises(ValidationError):
            AnalyticsRequest(
                source_file_id=3,
                max_categories=101,
            )

    def test_execution_response(self):
        response = AnalyticsExecutionResponse(
            analysis_id="test-analysis",
            source_file_id=3,
            status="completed",
            row_count=10,
            column_count=4,
            sections_completed=["overview"],
        )

        self.assertEqual(response.status, "completed")
        self.assertEqual(response.row_count, 10)


if __name__ == "__main__":
    unittest.main()
