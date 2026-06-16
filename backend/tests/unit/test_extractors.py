"""Unit tests for text extraction."""
from __future__ import annotations

import pytest

from app.core.exceptions import ValidationError
from app.rag.extractors import extract_text


def test_extract_txt() -> None:
    assert extract_text(b"hello world", "notes.txt") == "hello world"


def test_extract_unsupported_type_raises() -> None:
    with pytest.raises(ValidationError):
        extract_text(b"data", "image.png")


def test_extract_empty_text_raises() -> None:
    with pytest.raises(ValidationError):
        extract_text(b"   ", "blank.txt")
