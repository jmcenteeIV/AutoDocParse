import pytest
from app.services.loader import load_document


def test_load_document_pdf():
    content = b"%PDF-1.4"
    loaded = load_document(content, "test.pdf", "application/pdf")
    assert loaded.doc_type == "pdf"
    assert loaded.filename == "test.pdf"
    assert loaded.mime_type == "application/pdf"


def test_load_document_image_png():
    content = b"\x89PNG\r\n\x1a\n"
    loaded = load_document(content, "test.png", "image/png")
    assert loaded.doc_type == "image"
    assert loaded.filename == "test.png"
    assert loaded.mime_type == "image/png"


def test_load_document_unsupported_mime():
    with pytest.raises(ValueError, match="Unsupported MIME type"):
        load_document(b"some data", "test.txt", "text/plain")
