import unittest

import pandas as pd

from app.data_integration.entity_resolution import (
    normalize_entity_value,
    similarity_score,
    compare_records,
    find_exact_duplicate_groups,
    find_duplicate_candidates,
    group_duplicate_candidates,
    build_resolution_report,
)


class TestEntityResolution(unittest.TestCase):

    def setUp(self):
        self.data = pd.DataFrame({
            "name": [
                "Rahul Sharma",
                "Rahul Sharma",
                "Rahul S Sharma",
                "Amit Verma",
            ],
            "email": [
                "rahul@example.com",
                "rahul@example.com",
                "rahul@example.com",
                "amit@example.com",
            ],
        })

    def test_text_normalization(self):
        self.assertEqual(
            normalize_entity_value("  Rahul   SHARMA  "),
            "rahul sharma",
        )

    def test_punctuation_normalization(self):
        self.assertEqual(
            normalize_entity_value("ABC-Tech Pvt. Ltd."),
            "abc tech pvt ltd",
        )

    def test_unicode_normalization(self):
        self.assertEqual(
            normalize_entity_value("Café"),
            "cafe",
        )

    def test_null_normalization(self):
        self.assertEqual(normalize_entity_value(None), "")
        self.assertEqual(normalize_entity_value(float("nan")), "")

    def test_exact_similarity(self):
        self.assertEqual(
            similarity_score("Rahul Sharma", "rahul sharma"),
            1.0,
        )

    def test_empty_similarity(self):
        self.assertEqual(similarity_score(None, "Rahul"), 0.0)
        self.assertEqual(similarity_score(None, None), 0.0)

    def test_similarity_range(self):
        score = similarity_score("Rahul Sharma", "Rahul S Sharma")
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 1.0)

    def test_record_comparison(self):
        result = compare_records(
            {"name": "Rahul Sharma", "email": "a@example.com"},
            {"name": "Rahul Sharma", "email": "a@example.com"},
            ["name", "email"],
        )

        self.assertEqual(result["confidence"], 1.0)
        self.assertEqual(len(result["exact_fields"]), 2)

    def test_weighted_comparison(self):
        result = compare_records(
            {"name": "Rahul Sharma", "email": "a@example.com"},
            {"name": "Rahul S Sharma", "email": "different@example.com"},
            ["name", "email"],
            weights={"name": 3, "email": 1},
        )

        self.assertGreater(result["confidence"], 0.0)
        self.assertLess(result["confidence"], 1.0)

    def test_missing_fields_ignored(self):
        result = compare_records(
            {"name": "Rahul Sharma"},
            {"name": "Rahul Sharma"},
            ["name", "email"],
        )

        self.assertEqual(result["confidence"], 1.0)
        self.assertIsNone(result["field_scores"]["email"])

    def test_all_missing_fields(self):
        result = compare_records(
            {"name": None},
            {"name": None},
            ["name"],
        )

        self.assertEqual(result["confidence"], 0.0)
        self.assertEqual(result["compared_fields"], 0)

    def test_exact_duplicate_groups(self):
        groups = find_exact_duplicate_groups(
            self.data,
            ["name", "email"],
        )

        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["row_indices"], [0, 1])

    def test_exact_duplicate_groups_with_custom_index(self):
        dataframe = self.data.copy()
        dataframe.index = [10, 20, 30, 40]

        groups = find_exact_duplicate_groups(
            dataframe,
            ["name", "email"],
        )

        self.assertEqual(groups[0]["row_indices"], [0, 1])

    def test_fuzzy_candidate_detection(self):
        result = find_duplicate_candidates(
            self.data,
            ["name"],
            threshold=0.70,
        )

        self.assertGreaterEqual(
            result["statistics"]["candidate_count"],
            1,
        )

    def test_high_threshold(self):
        result = find_duplicate_candidates(
            self.data,
            ["name"],
            threshold=1.0,
        )

        self.assertTrue(
            all(
                item["confidence"] == 1.0
                for item in result["candidates"]
            )
        )

    def test_weighted_candidate_matching(self):
        result = find_duplicate_candidates(
            self.data,
            ["name", "email"],
            threshold=0.80,
            weights={"name": 1, "email": 3},
        )

        self.assertIn("statistics", result)

    def test_missing_comparison_column_rejected(self):
        with self.assertRaises(ValueError):
            find_duplicate_candidates(
                self.data,
                ["unknown"],
            )

    def test_invalid_threshold_rejected(self):
        with self.assertRaises(ValueError):
            find_duplicate_candidates(
                self.data,
                ["name"],
                threshold=1.5,
            )

    def test_comparison_limit(self):
        with self.assertRaises(ValueError):
            find_duplicate_candidates(
                self.data,
                ["name"],
                max_comparisons=2,
            )

    def test_invalid_weights_rejected(self):
        with self.assertRaises(ValueError):
            compare_records(
                {"name": "A"},
                {"name": "B"},
                ["name"],
                weights={"name": -1},
            )

    def test_duplicate_fields_rejected(self):
        with self.assertRaises(ValueError):
            compare_records(
                {"name": "A"},
                {"name": "B"},
                ["name", "name"],
            )

    def test_candidate_grouping(self):
        candidates = [
            {"row_a": 0, "row_b": 1},
            {"row_a": 1, "row_b": 2},
            {"row_a": 5, "row_b": 6},
        ]

        groups = group_duplicate_candidates(candidates)

        self.assertEqual(len(groups), 2)
        self.assertEqual(groups[0]["row_indices"], [0, 1, 2])
        self.assertEqual(groups[1]["row_indices"], [5, 6])

    def test_empty_candidate_grouping(self):
        self.assertEqual(group_duplicate_candidates([]), [])

    def test_invalid_candidate_rejected(self):
        with self.assertRaises(ValueError):
            group_duplicate_candidates([
                {"row_a": 1, "row_b": 1}
            ])

    def test_resolution_report(self):
        report = build_resolution_report(
            self.data,
            ["name", "email"],
            threshold=0.80,
        )

        self.assertEqual(report["summary"]["record_count"], 4)
        self.assertEqual(
            report["summary"]["exact_duplicate_group_count"],
            1,
        )
        self.assertIn("fuzzy_candidates", report)


if __name__ == "__main__":
    unittest.main()
