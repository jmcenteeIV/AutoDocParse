import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}")
async def get_job_status(job_id: str) -> JSONResponse:
    """
    Get the status of an async job.
    """
    raise HTTPException(status_code=404, detail="Job not found")
