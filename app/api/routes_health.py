import logging
from typing import Any

import pytesseract
from fastapi import APIRouter

logger = logging.getLogger(__name__)
router = APIRouter(prefix="", tags=["health"])


@router.get("/health")
async def health() -> dict[str, Any]:
    try:
        tess_version = pytesseract.get_tesseract_version()
        return {
            "status": "ok",
            "tesseract_version": str(tess_version).strip(),
        }
    except Exception as e:
        logger.error(f"Tesseract not available: {e}")
        raise
