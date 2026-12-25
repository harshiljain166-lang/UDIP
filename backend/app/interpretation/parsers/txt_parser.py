import re
from collections import Counter
from pathlib import Path


def interpret_text(file_path: str | Path, preview_chars: int = 2000) -> dict:
    path = Path(file_path)

    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Text file not found: {path}")

    if path.suffix.lower() != ".txt":
        raise ValueError("Only .txt files are supported.")

    if not 1 <= preview_chars <= 10000:
        raise ValueError("preview_chars must be between 1 and 10000.")

    raw_data = path.read_bytes()

    if b"\x00" in raw_data:
        raise ValueError("The file appears to contain binary data, not plain text.")

    encoding = None
    content = None

    for candidate in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            content = raw_data.decode(candidate)
            encoding = candidate
            break
        except UnicodeDecodeError:
            continue

    if content is None:
        raise ValueError("Unable to decode the text file.")

    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.splitlines()

    non_empty_lines = [line.strip() for line in lines if line.strip()]
    empty_lines = sum(1 for line in lines if not line.strip())

    line_counts = Counter(non_empty_lines)
    duplicate_lines = {
        line: count
        for line, count in line_counts.items()
        if count > 1
    }

    paragraphs = [
        paragraph.strip()
        for paragraph in re.split(r"\n\s*\n", normalized)
        if paragraph.strip()
    ]

    words = re.findall(r"\b[\w'-]+\b", content, flags=re.UNICODE)
    sentences = re.findall(r"[.!?]+(?=\s|$)", content)

    return {
        "filename": path.name,
        "format": "text",
        "status": "interpreted",
        "metadata": {
            "file_size_bytes": path.stat().st_size,
            "encoding": encoding,
            "character_count": len(content),
            "character_count_without_whitespace": len(
                re.sub(r"\s", "", content)
            ),
            "word_count": len(words),
            "line_count": len(lines),
            "non_empty_line_count": len(non_empty_lines),
            "empty_line_count": empty_lines,
            "paragraph_count": len(paragraphs),
            "estimated_sentence_count": len(sentences),
            "duplicate_line_count": len(duplicate_lines),
        },
        "duplicate_lines": duplicate_lines,
        "preview": content[:preview_chars],
        "preview_truncated": len(content) > preview_chars,
    }
