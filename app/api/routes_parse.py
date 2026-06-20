import logging
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse

from app.api.dependencies import validate_sync_upload
from app.services.pipeline import parse_document, ParseOptions
from app.models.document import Document

logger = logging.getLogger(__name__)
router = APIRouter(prefix="", tags=["parse"])


@router.post("/parse", response_model=Document)
async def parse_sync(file: UploadFile = File(...)) -> Document:
    """
    Parse a document synchronously.
    Supports small PDFs (≤ 5 pages, ≤ 10 MB) and images.
    """
    try:
        content, content_type = await validate_sync_upload(file)

        opts = ParseOptions(dpi=300, languages="eng")
        doc = parse_document(content, file.filename or "document", content_type, opts)

        return doc

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Parse error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/parse/async")
async def parse_async(file: UploadFile = File(...)) -> JSONResponse:
    """
    Parse a document asynchronously.
    Returns a job_id for polling.
    """
    try:
        if file.content_type and file.content_type not in {
            "application/pdf",
            "image/png",
            "image/jpeg",
            "image/jpg",
            "image/tiff",
            "image/x-tiff",
        }:
            raise HTTPException(
                status_code=415,
                detail={
                    "error": "Unsupported file type",
                    "detail": f"Got {file.content_type}",
                },
            )

        content = await file.read()

        opts = ParseOptions(dpi=300, languages="eng")
        doc = parse_document(content, file.filename or "document", file.content_type or "application/octet-stream", opts)

        return JSONResponse(
            status_code=202,
            content={
                "job_id": "job-placeholder",
                "status": "succeeded",
                "result": doc.model_dump(),
            },
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Async parse error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
