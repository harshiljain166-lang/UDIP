from pathlib import Path

from app.database.connection import SessionLocal
from app.models import DataSource
from app.interpretation.service import interpret_file


FILE_IDS = [3, 5, 7, 6, 8]


def inspect_value(value, indent=0):
    prefix = " " * indent

    if isinstance(value, dict):
        print(f"{prefix}DICT keys: {list(value.keys())}")

        for key, item in value.items():
            print(f"{prefix}  [{key}]")
            inspect_value(item, indent + 4)

    elif isinstance(value, list):
        print(f"{prefix}LIST length: {len(value)}")

        if value:
            print(f"{prefix}  First item:")
            inspect_value(value[0], indent + 4)

    else:
        preview = repr(value)
        if len(preview) > 160:
            preview = preview[:160] + "..."
        print(f"{prefix}{type(value).__name__}: {preview}")


def main():
    db = SessionLocal()

    try:
        for file_id in FILE_IDS:
            print("\n" + "=" * 65)
            print(f"FILE ID: {file_id}")
            print("=" * 65)

            record = db.get(DataSource, file_id)

            if record is None:
                print("ERROR: Database record not found")
                continue

            file_path = Path(record.file_path)

            print(f"Original filename: {record.filename}")
            print(f"File type: {record.file_type}")
            print(f"Physical file exists: {file_path.is_file()}")

            if not file_path.is_file():
                continue

            result = interpret_file(file_path)

            print("\nINTERPRETATION STRUCTURE:")
            inspect_value(result["interpretation"])

    finally:
        db.close()


if __name__ == "__main__":
    main()
