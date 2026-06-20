import pytest
from app.workers.job_store import InMemoryJobStore, JobStatus


@pytest.fixture
def store():
    return InMemoryJobStore()


@pytest.mark.asyncio
async def test_create_job(store):
    job_id = await store.create("test.pdf")
    assert job_id
    assert len(job_id) == 36  # UUID4 string length


@pytest.mark.asyncio
async def test_get_job(store):
    job_id = await store.create("test.pdf")
    job = await store.get(job_id)
    assert job is not None
    assert job.job_id == job_id
    assert job.status == JobStatus.PENDING


@pytest.mark.asyncio
async def test_mark_running(store):
    job_id = await store.create("test.pdf")
    await store.mark_running(job_id)
    job = await store.get(job_id)
    assert job.status == JobStatus.RUNNING


@pytest.mark.asyncio
async def test_mark_succeeded(store):
    job_id = await store.create("test.pdf")
    result = {"page_count": 1}
    await store.mark_succeeded(job_id, result)
    job = await store.get(job_id)
    assert job.status == JobStatus.SUCCEEDED
    assert job.result == result
    assert job.completed_at is not None


@pytest.mark.asyncio
async def test_mark_failed(store):
    job_id = await store.create("test.pdf")
    await store.mark_failed(job_id, "Test error", "TestError")
    job = await store.get(job_id)
    assert job.status == JobStatus.FAILED
    assert job.error is not None
    assert job.error.message == "Test error"
    assert job.error.type == "TestError"


@pytest.mark.asyncio
async def test_get_nonexistent(store):
    job = await store.get("nonexistent")
    assert job is None
