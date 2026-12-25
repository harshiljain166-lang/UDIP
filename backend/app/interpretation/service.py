from pathlib import Path

from app.interpretation.format_detector import detect_file_format
from app.interpretation.parsers.csv_parser import interpret_csv
from app.interpretation.parsers.excel_parser import interpret_excel
from app.interpretation.parsers.json_parser import interpret_json
from app.interpretation.parsers.txt_parser import interpret_text
from app.interpretation.parsers.pdf_parser import interpret_pdf


def interpret_file(file_path: str | Path) -> dict:
    path = Path(file_path)
    detection = detect_file_format(path)
    file_format = detection["format"]

    if file_format == "csv":
        interpretation = interpret_csv(path)
    elif file_format == "excel":
        interpretation = interpret_excel(path)
    elif file_format == "json":
        interpretation = interpret_json(path)
    elif file_format == "text":
        interpretation = interpret_text(path)
    elif file_format == "pdf":
        interpretation = interpret_pdf(path)
    else:
        raise NotImplementedError(
            f"Interpretation for {file_format} is not implemented yet."
        )

    return {
        "success": True,
        "file_detection": detection,
        "interpretation": interpretation,
    }
