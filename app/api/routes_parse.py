import logging
import asyncio
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse

from app.api.dependencies import validate_sync_upload
from app.services.pipeline import parse_document, ParseOptions
from app.models.document import Document
from app.workers.job_store import job_store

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

        loop = asyncio.get_event_loop()
        doc = await loop.run_in_executor(
            None,
            parse_document,
            content,
            file.filename or "document",
            content_type,
            opts
        )

        return doc

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Parse error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


async def _process_async_document(
    job_id: str,
    content: bytes,
    filename: str,
    content_type: str,
) -> None:
    """Background task to process a document asynchronously."""
    try:
        await job_store.mark_running(job_id)

        opts = ParseOptions(dpi=300, languages="eng")

        loop = asyncio.get_event_loop()
        doc = await loop.run_in_executor(
            None,
            parse_document,
            content,
            filename,
            content_type,
            opts
        )

        await job_store.mark_succeeded(job_id, doc.model_dump())
        logger.info(f"Job {job_id} completed successfully")

    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}", exc_info=True)
        await job_store.mark_failed(job_id, str(e), error_type="ProcessingError")


@router.post("/parse/async")
async def parse_async(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
) -> JSONResponse:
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
        filename = file.filename or "document"
        content_type = file.content_type or "application/octet-stream"

        job_id = await job_store.create(filename)

        background_tasks.add_task(
            _process_async_document,
            job_id,
            content,
            filename,
            content_type,
        )

        return JSONResponse(
            status_code=202,
            content={
                "job_id": job_id,
                "status": "pending",
                "status_url": f"/jobs/{job_id}",
            },
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Async parse creation error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
