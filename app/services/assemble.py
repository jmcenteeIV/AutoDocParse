import logging
from typing import Any
import numpy as np
import pytesseract

from app.models.document import (
    Document,
    Page,
    Source,
    Meta,
    Block,
)

logger = logging.getLogger(__name__)


def assemble_document(
    filename: str,
    mime_type: str,
    page_count: int,
    pages_data: list[dict[str, Any]],
    processing_ms: int,
) -> Document:
    """
    Assemble a Document from processing results.
    Each item in pages_data should have:
    - page_number (int)
    - width (int)
    - height (int)
    - blocks (list[Block])
    """
    source = Source(
        filename=filename,
        mime_type=mime_type,
        page_count=page_count,
    )

    pages = []
    for page_data in pages_data:
        page = Page(
            page_number=page_data["page_number"],
            width=page_data["width"],
            height=page_data["height"],
            blocks=page_data.get("blocks", []),
        )
        pages.append(page)

    try:
        tess_version = pytesseract.get_tesseract_version()
        tess_version_str = str(tess_version).strip()
    except Exception:
        tess_version_str = "unknown"

    meta = Meta(
        processing_ms=processing_ms,
        tesseract_version=tess_version_str,
        pipeline_version="1.0.0",
    )

    return Document(
        source=source,
        pages=pages,
        meta=meta,
    )
