import logging
import asyncio
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel

logger = logging.getLogger(__name__)


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class JobError(BaseModel):
    message: str
    type: str


class JobResult(BaseModel):
    result: Optional[dict] = None
    error: Optional[JobError] = None


class Job(BaseModel):
    job_id: str
    status: JobStatus
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None
    result: Optional[dict] = None
    error: Optional[JobError] = None


class InMemoryJobStore:
    """
    Thread-safe in-memory job store using asyncio.Lock.
    Suitable for single-worker deployment.
    """

    def __init__(self):
        self.jobs: dict[str, Job] = {}
        self.lock = asyncio.Lock()

    async def create(self, filename: str) -> str:
        """Create a new job. Returns job_id."""
        async with self.lock:
            job_id = str(uuid4())
            job = Job(
                job_id=job_id,
                status=JobStatus.PENDING,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            self.jobs[job_id] = job
            logger.info(f"Created job {job_id} for {filename}")
            return job_id

    async def mark_running(self, job_id: str) -> None:
        """Mark job as running."""
        async with self.lock:
            if job_id in self.jobs:
                self.jobs[job_id].status = JobStatus.RUNNING
                self.jobs[job_id].updated_at = datetime.utcnow()

    async def mark_succeeded(self, job_id: str, result: dict) -> None:
        """Mark job as succeeded with a result."""
        async with self.lock:
            if job_id in self.jobs:
                self.jobs[job_id].status = JobStatus.SUCCEEDED
                self.jobs[job_id].result = result
                self.jobs[job_id].updated_at = datetime.utcnow()
                self.jobs[job_id].completed_at = datetime.utcnow()

    async def mark_failed(self, job_id: str, error: str, error_type: str = "ProcessingError") -> None:
        """Mark job as failed with an error."""
        async with self.lock:
            if job_id in self.jobs:
                self.jobs[job_id].status = JobStatus.FAILED
                self.jobs[job_id].error = JobError(message=error, type=error_type)
                self.jobs[job_id].updated_at = datetime.utcnow()
                self.jobs[job_id].completed_at = datetime.utcnow()

    async def get(self, job_id: str) -> Optional[Job]:
        """Get job by ID."""
        async with self.lock:
            return self.jobs.get(job_id)

    async def cleanup_old_jobs(self, ttl_seconds: int = 3600) -> None:
        """Remove completed jobs older than ttl_seconds."""
        async with self.lock:
            now = datetime.utcnow()
            jobs_to_delete = []
            for job_id, job in self.jobs.items():
                if job.completed_at and (now - job.completed_at).total_seconds() > ttl_seconds:
                    jobs_to_delete.append(job_id)
            for job_id in jobs_to_delete:
                del self.jobs[job_id]
                logger.info(f"Cleaned up old job {job_id}")


job_store = InMemoryJobStore()
