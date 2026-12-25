from pathlib import Path

from app.database.connection import SessionLocal
from app.models import DataSource
from app.interpretation.service import interpret_file
from app.representation.service import normalize_interpretation


FILE_IDS = [3, 5, 7, 6, 8]


def run_tests():
    db = SessionLocal()

    try:
        for file_id in FILE_IDS:
            record = db.get(DataSource, file_id)

            assert record is not None, f"Missing database record: {file_id}"

            file_path = Path(record.file_path)
            assert file_path.is_file(), f"Missing physical file: {file_id}"

            interpreted = interpret_file(file_path)

            detection = interpreted["file_detection"]
            interpretation = interpreted["interpretation"]

            result = normalize_interpretation(
                file_id=file_id,
                original_filename=record.filename,
                storage_filename=file_path.name,
                file_format=detection["format"],
                file_size_bytes=file_path.stat().st_size,
                interpretation=interpretation,
            )

            assert result.source.file_id == file_id
            assert result.source.original_filename == record.filename
            assert result.source.file_format == detection["format"]

            serialized = result.model_dump(mode="json")
            assert serialized["representation_id"]

            if file_id == 3:
                assert len(result.tables) == 1
                assert result.tables[0].row_count == 5
                assert len(result.tables[0].columns) == 5
                print("PASS: Real CSV normalization")

            elif file_id == 5:
                assert len(result.tables) == 2
                assert result.tables[0].name == "Customers"
                assert result.tables[1].name == "Summary"
                print("PASS: Real Excel multi-sheet normalization")

            elif file_id == 7:
                assert len(result.tables) == 1
                assert result.tables[0].row_count == 5
                assert result.tables[0].metadata.get("structure")
                print("PASS: Real JSON normalization and structure preservation")

            elif file_id == 6:
                assert result.document is not None
                assert result.document.character_count == 150
                assert "UDIP Integration Test" in result.document.preview_text
                print("PASS: Real TXT normalization")

            elif file_id == 8:
                assert result.document is not None
                assert result.document.page_count == 1
                assert result.document.character_count == 0
                print("PASS: Real PDF normalization")

            print(
                f"  Representation ID: {result.representation_id}"
            )
            print(
                f"  Content type: {result.content_type}"
            )

        print("\nALL LIVE UDRE ADAPTER TESTS PASSED")

    finally:
        db.close()


if __name__ == "__main__":
    run_tests()
