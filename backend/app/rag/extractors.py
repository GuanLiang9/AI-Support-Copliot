"""Text extraction from supported document formats (PDF, DOCX, TXT)."""
from __future__ import annotations

import io
from pathlib import Path

from app.core.exceptions import ValidationError
from app.core.logging import get_logger

logger = get_logger(__name__)


def extract_text(data: bytes, filename: str) -> str:
    """Dispatch to the right extractor based on file extension.

    Returns the document's plain text. Raises :class:`ValidationError` for
    unsupported types or unreadable files.
    """
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        text = _extract_pdf(data)
    elif suffix == ".docx":
        text = _extract_docx(data)
    elif suffix == ".txt":
        text = data.decode("utf-8", errors="replace")
    else:
        raise ValidationError(f"Unsupported file type: {suffix}")

    text = text.strip()
    if not text:
        raise ValidationError("No extractable text found in the document.")
    return text


def _extract_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise ValidationError(f"Could not read PDF: {exc}") from exc
    pages = [(page.extract_text() or "") for page in reader.pages]
    return "\n\n".join(pages)


def _extract_docx(data: bytes) -> str:
    from docx import Document as DocxDocument

    try:
        doc = DocxDocument(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise ValidationError(f"Could not read DOCX: {exc}") from exc
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    # Include table cell text, which python-docx keeps outside ``paragraphs``.
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)
