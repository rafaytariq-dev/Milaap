"""Reliable SKIP LOCKED worker with retries and stale-lock recovery."""

import asyncio
import contextlib
import logging
import time
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select, update

from app.core.config import get_settings
from app.db.session import get_sessionmaker
from app.integrations.sms_gateway import SendError
from app.models.job import Job, JobStatus
from app.models.message import Message, MessageStatus
from app.worker.registry import handlers


def _register_handlers() -> None:
    """Import modules that register @job_handler functions."""
    import app.agents.intake.agent
    import app.agents.verification.agent
    import app.services.matcher
    import app.services.messaging
    import app.services.privacy
    import app.services.reunifications  # noqa: F401


logger = logging.getLogger(__name__)
_last_heartbeat: datetime | None = None


def get_worker_heartbeat() -> datetime | None:
    return _last_heartbeat


async def _claim() -> Job | None:
    now = datetime.now(UTC)
    settings = get_settings()
    async with get_sessionmaker()() as session, session.begin():
        await session.execute(
            update(Job)
            .where(Job.status == JobStatus.RUNNING, Job.locked_at < now - timedelta(minutes=2))
            .values(status=JobStatus.QUEUED, locked_at=None, locked_by=None)
        )
        job = await session.scalar(
            select(Job)
            .where(
                or_(Job.status == JobStatus.QUEUED, Job.status == JobStatus.FAILED),
                Job.run_after <= now,
            )
            .order_by(Job.run_after, Job.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if job is None:
            return None
        job.status = JobStatus.RUNNING
        job.locked_at = now
        job.locked_by = settings.worker_id
        job.attempts += 1
        await session.flush()
        session.expunge(job)
        return job


async def _finish(job: Job, error: Exception | None) -> None:
    async with get_sessionmaker()() as session, session.begin():
        current = await session.get(Job, job.id, with_for_update=True)
        if current is None:
            return
        current.locked_at = None
        current.locked_by = None
        if error is None:
            current.status = JobStatus.SUCCEEDED
            current.last_error = None
            return
        current.last_error = str(error)[:2000]
        retryable = isinstance(error, SendError) and error.retryable
        if not retryable or current.attempts >= current.max_attempts:
            current.status = JobStatus.DEAD
            if current.type == "sms.send" and current.payload.get("message_id"):
                message = await session.get(Message, uuid.UUID(str(current.payload["message_id"])))
                if message is not None:
                    message.status = MessageStatus.FAILED
                    message.error = current.last_error
        else:
            current.status = JobStatus.FAILED
            delay = min(300, 5 * (2 ** max(0, current.attempts - 1)))
            current.run_after = datetime.now(UTC) + timedelta(seconds=delay)


async def run_once() -> bool:
    _register_handlers()
    job = await _claim()
    if job is None:
        return False
    started = time.perf_counter()
    error: Exception | None = None
    try:
        handler = handlers.get(job.type)
        if handler is None:
            raise RuntimeError(f"No handler registered for {job.type}")
        async with get_sessionmaker()() as session, session.begin():
            await handler(job.payload, session)
    except Exception as exc:
        error = exc
    await _finish(job, error)
    logger.info(
        "job run",
        extra={
            "job_id": str(job.id),
            "job_type": job.type,
            "attempt": job.attempts,
            "duration_ms": round((time.perf_counter() - started) * 1000, 1),
        },
    )
    return True


async def _ensure_periodic_jobs() -> None:
    now = datetime.now(UTC)
    async with get_sessionmaker()() as session, session.begin():
        for job_type, delay in (
            ("verify.expire", timedelta(minutes=10)),
            ("privacy.purge", timedelta(hours=24)),
        ):
            existing = await session.scalar(
                select(Job.id)
                .where(
                    Job.type == job_type,
                    or_(Job.status == JobStatus.QUEUED, Job.status == JobStatus.RUNNING),
                )
                .limit(1)
            )
            if existing is None:
                session.add(
                    Job(
                        type=job_type,
                        payload={},
                        status=JobStatus.QUEUED,
                        run_after=now + delay,
                    )
                )


async def run(stop: asyncio.Event) -> None:
    global _last_heartbeat
    last_expire_check = 0.0
    while not stop.is_set():
        _last_heartbeat = datetime.now(UTC)
        now_mono = time.monotonic()
        if now_mono - last_expire_check >= 60.0:
            last_expire_check = now_mono
            with contextlib.suppress(Exception):
                await _ensure_periodic_jobs()
        if not await run_once():
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=get_settings().worker_poll_seconds)
