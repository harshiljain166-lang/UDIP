from pathlib import Path
from pypdf import PdfReader


def interpret_pdf(file_path: str | Path, preview_pages: int = 5) -> dict:
    path = Path(file_path)

    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"PDF file not found: {path}")

    if path.suffix.lower() != ".pdf":
        raise ValueError("Only .pdf files are supported.")

    if not 1 <= preview_pages <= 50:
        raise ValueError("preview_pages must be between 1 and 50.")

    try:
        reader = PdfReader(str(path), strict=False)

        if reader.is_encrypted:
            try:
                result = reader.decrypt("")
                if result == 0:
                    raise ValueError("The PDF is password-protected.")
            except Exception as error:
                raise ValueError(
                    "The PDF is encrypted or password-protected."
                ) from error

        page_results = []
        total_text = []
        blank_pages = 0

        for page_number, page in enumerate(reader.pages, start=1):
            extracted_text = page.extract_text() or ""
            total_text.append(extracted_text)

            if not extracted_text.strip():
                blank_pages += 1

            if page_number <= preview_pages:
                page_results.append({
                    "page_number": page_number,
                    "character_count": len(extracted_text),
                    "word_count": len(extracted_text.split()),
                    "is_blank": not bool(extracted_text.strip()),
                    "text_preview": extracted_text[:2000],
                    "preview_truncated": len(extracted_text) > 2000,
                })

        combined_text = "\n".join(total_text)

        metadata = reader.metadata
        document_metadata = {}

        if metadata:
            for key, value in metadata.items():
                document_metadata[str(key).lstrip("/")] = (
                    str(value) if value is not None else None
                )

        return {
            "filename": path.name,
            "format": "pdf",
            "status": "interpreted",
            "metadata": {
                "file_size_bytes": path.stat().st_size,
                "page_count": len(reader.pages),
                "extracted_character_count": len(combined_text),
                "extracted_word_count": len(combined_text.split()),
                "blank_pages": blank_pages,
                "pages_with_text": len(reader.pages) - blank_pages,
                "metadata": document_metadata,
            },
            "pages": page_results,
            "preview_truncated": len(reader.pages) > preview_pages,
        }

    except ValueError:
        raise
    except Exception as error:
        raise ValueError(f"PDF interpretation failed: {error}") from error
