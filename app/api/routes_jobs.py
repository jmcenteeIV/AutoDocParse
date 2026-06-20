import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from app.workers.job_store import job_store

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}")
async def get_job_status(job_id: str) -> JSONResponse:
    """
    Get the status of an async job.
    Returns the full job details including result or error.
    """
    job = await job_store.get(job_id)

    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    response = {
        "job_id": job.job_id,
        "status": job.status.value,
        "created_at": job.created_at.isoformat(),
        "updated_at": job.updated_at.isoformat(),
    }

    if job.completed_at:
        response["completed_at"] = job.completed_at.isoformat()

    if job.result:
        response["result"] = job.result

    if job.error:
        response["error"] = {
            "message": job.error.message,
            "type": job.error.type,
        }

    return JSONResponse(status_code=200, content=response)
