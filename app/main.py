from contextlib import asynccontextmanager
import logging
import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.logging_config import setup_logging
from app.api import routes_health, routes_parse, routes_jobs
from app.workers.job_store import job_store

setup_logging(settings.log_level)
logger = logging.getLogger(__name__)


async def cleanup_jobs_task() -> None:
    """Periodically clean up old jobs."""
    while True:
        try:
            await asyncio.sleep(600)
            await job_store.cleanup_old_jobs(ttl_seconds=3600)
        except Exception as e:
            logger.error(f"Job cleanup error: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Starting {settings.app_name}")
    cleanup_task = asyncio.create_task(cleanup_jobs_task())
    try:
        yield
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        logger.info(f"Shutting down {settings.app_name}")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description="Self-hosted document parser: extracts text, detects checkboxes/circles",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(routes_health.router)
    app.include_router(routes_parse.router)
    app.include_router(routes_jobs.router)

    return app


app = create_app()
