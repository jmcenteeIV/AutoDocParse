import logging
from typing import NamedTuple

logger = logging.getLogger(__name__)

SUPPORTED_MIMES = {
    "application/pdf": "pdf",
    "image/png": "image",
    "image/jpeg": "image",
    "image/jpg": "image",
    "image/tiff": "image",
}


class LoadedDoc(NamedTuple):
    doc_type: str  # "pdf" or "image"
    content: bytes
    filename: str
    mime_type: str


def load_document(content: bytes, filename: str, mime_type: str) -> LoadedDoc:
    """
    Load and validate a document.
    Returns a LoadedDoc with doc_type set to "pdf" or "image".
    """
    if mime_type not in SUPPORTED_MIMES:
        raise ValueError(f"Unsupported MIME type: {mime_type}")

    doc_type = SUPPORTED_MIMES[mime_type]
    return LoadedDoc(
        doc_type=doc_type,
        content=content,
        filename=filename,
        mime_type=mime_type,
    )
