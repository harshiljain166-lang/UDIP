import unittest

from pydantic import ValidationError

from app.data_integration.models import (
    IntegrationJobCreate,
    IntegrationSourceSpec,
)


class TestIntegrationModels(unittest.TestCase):

    def test_valid_registration(self):
        request = IntegrationJobCreate(
            owner_id=2,
            operation="join",
            sources=[
                IntegrationSourceSpec(source_file_id=3, alias="customers"),
                IntegrationSourceSpec(source_file_id=5, alias="orders"),
            ],
        )

        self.assertEqual(request.owner_id, 2)
        self.assertEqual(len(request.sources), 2)

    def test_duplicate_source_rejected(self):
        with self.assertRaises(ValidationError):
            IntegrationJobCreate(
                owner_id=2,
                operation="join",
                sources=[
                    IntegrationSourceSpec(source_file_id=3),
                    IntegrationSourceSpec(source_file_id=3),
                ],
            )

    def test_single_source_rejected(self):
        with self.assertRaises(ValidationError):
            IntegrationJobCreate(
                owner_id=2,
                operation="join",
                sources=[
                    IntegrationSourceSpec(source_file_id=3),
                ],
            )

    def test_invalid_operation_rejected(self):
        with self.assertRaises(ValidationError):
            IntegrationJobCreate(
                owner_id=2,
                operation="invalid",
                sources=[
                    IntegrationSourceSpec(source_file_id=3),
                    IntegrationSourceSpec(source_file_id=5),
                ],
            )

    def test_invalid_owner_rejected(self):
        with self.assertRaises(ValidationError):
            IntegrationJobCreate(
                owner_id=0,
                operation="join",
                sources=[
                    IntegrationSourceSpec(source_file_id=3),
                    IntegrationSourceSpec(source_file_id=5),
                ],
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
