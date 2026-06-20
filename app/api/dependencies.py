import logging
from fastapi import UploadFile, HTTPException

from app.services import rasterizer
from app.config import settings

logger = logging.getLogger(__name__)

ALLOWED_MIMES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/tiff",
    "image/x-tiff",
}


async def validate_sync_upload(file: UploadFile) -> tuple[bytes, str]:
    """
    Validate an upload for sync processing.
    Checks content-type, file size, and (for PDFs) page count.
    Raises HTTPException if validation fails.
    """
    if file.content_type not in ALLOWED_MIMES:
        raise HTTPException(
            status_code=415,
            detail={
                "error": "Unsupported file type",
                "detail": f"Expected one of {ALLOWED_MIMES}, got {file.content_type}",
            },
        )

    content = await file.read()

    if len(content) > settings.max_sync_size_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail={
                "error": "Document too large for sync processing",
                "use": "POST /parse/async",
                "detail": f"Max size: {settings.max_sync_size_mb} MB",
            },
        )

    if file.content_type == "application/pdf":
        try:
            page_count = rasterizer.get_pdf_page_count(content)
            if page_count > settings.max_sync_pages:
                raise HTTPException(
                    status_code=413,
                    detail={
                        "error": "Document too large for sync processing",
                        "use": "POST /parse/async",
                        "detail": f"PDF has {page_count} pages; max is {settings.max_sync_pages}",
                    },
                )
        except Exception as e:
            logger.error(f"Failed to check PDF page count: {e}")
            raise HTTPException(status_code=400, detail="Invalid PDF file")

    return content, file.content_type
