import unittest

import pandas as pd

from app.data_integration.conflict_resolution import (
    detect_conflicts,
    resolve_conflicts,
)


class TestConflictResolution(unittest.TestCase):

    def setUp(self):
        self.data = pd.DataFrame({
            "customer_id": [1, 1, 2, 2],
            "name": [
                "Rahul Sharma",
                "Rahul S Sharma",
                "Amit Verma",
                "Amit Verma",
            ],
            "city": [
                "Bhopal",
                "Indore",
                "Delhi",
                "Delhi",
            ],
            "email": [
                "rahul@example.com",
                "rahul@example.com",
                "amit@example.com",
                "amit@example.com",
            ],
            "source": ["crm", "legacy", "crm", "legacy"],
            "updated_at": [
                "2026-01-01",
                "2026-02-01",
                "2026-01-01",
                "2026-02-01",
            ],
        })

    def test_conflict_detection(self):
        result = detect_conflicts(
            self.data,
            ["customer_id"],
            ["name", "city", "email"],
            source_column="source",
        )

        self.assertEqual(result["statistics"]["conflict_count"], 2)

    def test_same_values_not_conflict(self):
        result = detect_conflicts(
            self.data,
            ["customer_id"],
            ["email"],
        )

        self.assertEqual(result["statistics"]["conflict_count"], 0)

    def test_case_and_punctuation_normalization(self):
        dataframe = pd.DataFrame({
            "id": [1, 1],
            "name": ["ABC-Tech Pvt. Ltd.", "abc tech pvt ltd"],
        })

        result = detect_conflicts(
            dataframe,
            ["id"],
            ["name"],
        )

        self.assertEqual(result["statistics"]["conflict_count"], 0)

    def test_missing_values_ignored(self):
        dataframe = pd.DataFrame({
            "id": [1, 1],
            "city": [None, "Bhopal"],
        })

        result = detect_conflicts(
            dataframe,
            ["id"],
            ["city"],
        )

        self.assertEqual(result["statistics"]["conflict_count"], 0)

    def test_source_values_in_conflict_report(self):
        result = detect_conflicts(
            self.data,
            ["customer_id"],
            ["city"],
            source_column="source",
        )

        conflict = result["conflicts"][0]

        self.assertEqual(conflict["field"], "city")
        self.assertIn("source", conflict["values"][0])

    def test_source_priority_resolution(self):
        result = resolve_conflicts(
            self.data,
            ["customer_id"],
            ["name", "city", "email"],
            strategy="source_priority",
            source_column="source",
            source_priority={"crm": 1, "legacy": 2},
        )

        df = result["dataframe"]

        self.assertEqual(df.loc[0, "city"], "Bhopal")
        self.assertEqual(df.loc[0, "name"], "Rahul Sharma")
        self.assertEqual(
            result["statistics"]["conflicts_resolved"],
            2,
        )

    def test_source_priority_uses_lower_number(self):
        result = resolve_conflicts(
            self.data,
            ["customer_id"],
            ["city"],
            strategy="source_priority",
            source_column="source",
            source_priority={"crm": 10, "legacy": 1},
        )

        self.assertEqual(
            result["dataframe"].loc[0, "city"],
            "Indore",
        )

    def test_latest_wins_resolution(self):
        result = resolve_conflicts(
            self.data,
            ["customer_id"],
            ["city"],
            strategy="latest_wins",
            timestamp_column="updated_at",
            source_column="source",
        )

        self.assertEqual(
            result["dataframe"].loc[0, "city"],
            "Indore",
        )

    def test_most_complete_resolution(self):
        dataframe = pd.DataFrame({
            "id": [1, 1],
            "name": ["Rahul", "Rahul Sharma"],
            "city": [None, "Bhopal"],
            "phone": [None, "9999999999"],
        })

        result = resolve_conflicts(
            dataframe,
            ["id"],
            ["name", "city", "phone"],
            strategy="most_complete",
        )

        self.assertEqual(
            result["dataframe"].loc[0, "name"],
            "Rahul Sharma",
        )

    def test_manual_resolution(self):
        result = resolve_conflicts(
            self.data,
            ["customer_id"],
            ["city"],
            strategy="manual",
        )

        self.assertTrue(pd.isna(result["dataframe"].loc[0, "city"]))
        self.assertEqual(
            result["statistics"]["conflicts_unresolved"],
            1,
        )

    def test_non_conflicting_values_preserved(self):
        result = resolve_conflicts(
            self.data,
            ["customer_id"],
            ["email"],
            strategy="manual",
        )

        self.assertEqual(
            result["dataframe"].loc[0, "email"],
            "rahul@example.com",
        )

    def test_multiple_entities(self):
        result = resolve_conflicts(
            self.data,
            ["customer_id"],
            ["city"],
            strategy="manual",
        )

        self.assertEqual(len(result["dataframe"]), 2)

    def test_multi_column_entity_keys(self):
        dataframe = pd.DataFrame({
            "country": ["IN", "IN", "US"],
            "id": [1, 1, 1],
            "city": ["Bhopal", "Indore", "New York"],
        })

        result = detect_conflicts(
            dataframe,
            ["country", "id"],
            ["city"],
        )

        self.assertEqual(result["statistics"]["entity_count"], 2)
        self.assertEqual(result["statistics"]["conflict_count"], 1)

    def test_missing_entity_key_grouping(self):
        dataframe = pd.DataFrame({
            "id": [None, None, 2],
            "city": ["Bhopal", "Indore", "Delhi"],
        })

        result = detect_conflicts(
            dataframe,
            ["id"],
            ["city"],
        )

        self.assertEqual(result["statistics"]["conflict_count"], 1)

    def test_missing_source_column_rejected(self):
        with self.assertRaises(ValueError):
            detect_conflicts(
                self.data,
                ["customer_id"],
                ["city"],
                source_column="unknown",
            )

    def test_missing_entity_key_rejected(self):
        with self.assertRaises(ValueError):
            detect_conflicts(
                self.data,
                ["unknown"],
                ["city"],
            )

    def test_empty_fields_rejected(self):
        with self.assertRaises(ValueError):
            detect_conflicts(
                self.data,
                ["customer_id"],
                [],
            )

    def test_overlapping_entity_and_field_rejected(self):
        with self.assertRaises(ValueError):
            detect_conflicts(
                self.data,
                ["customer_id"],
                ["customer_id"],
            )

    def test_invalid_strategy_rejected(self):
        with self.assertRaises(ValueError):
            resolve_conflicts(
                self.data,
                ["customer_id"],
                ["city"],
                strategy="random",
            )

    def test_source_priority_requires_source_column(self):
        with self.assertRaises(ValueError):
            resolve_conflicts(
                self.data,
                ["customer_id"],
                ["city"],
                strategy="source_priority",
                source_priority={"crm": 1},
            )

    def test_latest_wins_requires_timestamp(self):
        with self.assertRaises(ValueError):
            resolve_conflicts(
                self.data,
                ["customer_id"],
                ["city"],
                strategy="latest_wins",
            )

    def test_source_priority_requires_known_source(self):
        dataframe = self.data.copy()
        dataframe.loc[0, "source"] = "unknown"

        with self.assertRaises(ValueError):
            resolve_conflicts(
                dataframe,
                ["customer_id"],
                ["city"],
                strategy="source_priority",
                source_column="source",
                source_priority={"crm": 1},
            )

    def test_audit_trail(self):
        result = resolve_conflicts(
            self.data,
            ["customer_id"],
            ["city"],
            strategy="source_priority",
            source_column="source",
            source_priority={"crm": 1, "legacy": 2},
        )

        self.assertEqual(len(result["audit_trail"]), 1)
        self.assertEqual(
            result["audit_trail"][0]["status"],
            "resolved",
        )

    def test_unresolved_audit_trail(self):
        result = resolve_conflicts(
            self.data,
            ["customer_id"],
            ["city"],
            strategy="manual",
        )

        self.assertEqual(
            result["audit_trail"][0]["status"],
            "unresolved",
        )

    def test_resolution_statistics(self):
        result = resolve_conflicts(
            self.data,
            ["customer_id"],
            ["city"],
            strategy="manual",
        )

        stats = result["statistics"]

        self.assertEqual(stats["input_rows"], 4)
        self.assertEqual(stats["output_rows"], 2)
        self.assertEqual(stats["conflicts_detected"], 1)
        self.assertEqual(stats["conflicts_unresolved"], 1)


if __name__ == "__main__":
    unittest.main()
