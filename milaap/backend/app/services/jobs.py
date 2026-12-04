"""Transactional job enqueueing."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.job import Job


async def enqueue(
    session: AsyncSession,
    type: str,
    payload: dict[str, Any],
    run_after: datetime | None = None,
) -> Job:
    job = Job(
        type=type,
        payload=payload,
        max_attempts=get_settings().job_max_attempts,
        run_after=run_after or datetime.now(UTC),
    )
    session.add(job)
    await session.flush()
    return job
