"""Admin-only operations endpoints: system status, job retry, retention purge, invariants."""

import statistics
import uuid
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select

from app.agents.llm import get_primary_circuit
from app.api.deps import SessionDep, require_roles
from app.core.config import get_settings
from app.core.errors import AppError
from app.models.agent import AgentRun
from app.models.audit import AuditLog
from app.models.enums import ActorType, Role
from app.models.job import Job, JobStatus
from app.schemas.auth import CurrentUser
from app.schemas.common import Envelope
from app.services.audit import record_audit
from app.services.invariants import check_invariants
from app.services.privacy import purge_expired_data

router = APIRouter(prefix="/admin", tags=["admin"])
Admin = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]


class DeadJobOut(BaseModel):
    id: uuid.UUID
    type: str
    attempts: int
    last_error: str | None
    created_at: datetime


class AgentActivityTodayOut(BaseModel):
    runs_by_agent_status: dict[str, dict[str, int]]
    fallback_count: int
    median_duration_ms: float | None
    tokens_today: int
    daily_token_budget: int
    circuit_open: bool
    circuit_reason: str | None


class PrivacyPurgeStatusOut(BaseModel):
    last_run_at: datetime | None
    last_counts: dict[str, Any] | None


class AdminSystemOut(BaseModel):
    jobs_by_status: dict[str, int]
    jobs_by_type: dict[str, int]
    dead_jobs: list[DeadJobOut]
    agent_activity_today: AgentActivityTodayOut
    privacy_purge: PrivacyPurgeStatusOut
    scripted_mode: bool


@router.get("/system", response_model=Envelope[AdminSystemOut])
async def get_admin_system(_user: Admin, session: SessionDep) -> Envelope[AdminSystemOut]:
    settings = get_settings()

    status_rows = (
        await session.execute(select(Job.status, func.count(Job.id)).group_by(Job.status))
    ).all()
    jobs_by_status = {status.value: int(cnt) for status, cnt in status_rows}

    type_rows = (
        await session.execute(select(Job.type, func.count(Job.id)).group_by(Job.type))
    ).all()
    jobs_by_type = {str(job_type): int(cnt) for job_type, cnt in type_rows}

    dead_rows = (
        (
            await session.execute(
                select(Job)
                .where(Job.status == JobStatus.DEAD)
                .order_by(Job.created_at.desc())
                .limit(50)
            )
        )
        .scalars()
        .all()
    )
    dead_jobs = [
        DeadJobOut(
            id=j.id,
            type=j.type,
            attempts=j.attempts,
            last_error=j.last_error,
            created_at=j.created_at,
        )
        for j in dead_rows
    ]

    today_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    today_runs = (
        (await session.execute(select(AgentRun).where(AgentRun.started_at >= today_start)))
        .scalars()
        .all()
    )
    runs_by_agent_status: dict[str, dict[str, int]] = {}
    fallback_count = 0
    durations_ms: list[float] = []
    tokens_today = 0
    for r in today_runs:
        agent_map = runs_by_agent_status.setdefault(r.agent.value, {})
        agent_map[r.status.value] = agent_map.get(r.status.value, 0) + 1
        if r.status.value == "fallback":
            fallback_count += 1
        if r.finished_at is not None:
            durations_ms.append(max(0.0, (r.finished_at - r.started_at).total_seconds() * 1000.0))
        tokens_today += int(r.tokens_in) + int(r.tokens_out)

    median_ms = round(statistics.median(durations_ms), 1) if durations_ms else None
    circuit = get_primary_circuit()

    last_purge = (
        await session.execute(
            select(AuditLog)
            .where(AuditLog.action == "privacy_purged")
            .order_by(AuditLog.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    return Envelope(
        data=AdminSystemOut(
            jobs_by_status=jobs_by_status,
            jobs_by_type=jobs_by_type,
            dead_jobs=dead_jobs,
            agent_activity_today=AgentActivityTodayOut(
                runs_by_agent_status=runs_by_agent_status,
                fallback_count=fallback_count,
                median_duration_ms=median_ms,
                tokens_today=tokens_today,
                daily_token_budget=settings.llm_daily_token_budget,
                circuit_open=circuit.is_open(),
                circuit_reason=circuit.reason,
            ),
            privacy_purge=PrivacyPurgeStatusOut(
                last_run_at=last_purge.created_at if last_purge else None,
                last_counts=last_purge.details if last_purge else None,
            ),
            scripted_mode=settings.llm_provider == "scripted",
        )
    )


@router.post("/jobs/{job_id}/retry", response_model=Envelope[dict[str, str]])
async def retry_dead_job(
    job_id: uuid.UUID, user: Admin, session: SessionDep
) -> Envelope[dict[str, str]]:
    job = await session.get(Job, job_id, with_for_update=True)
    if job is None:
        raise AppError("job_not_found", "Job not found.", 404)
    job.status = JobStatus.QUEUED
    job.attempts = 0
    job.last_error = None
    job.locked_at = None
    job.locked_by = None
    job.run_after = datetime.now(UTC)
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=user.id,
        action="job_retried",
        entity="job",
        entity_id=job.id,
        details={"job_type": job.type},
    )
    await session.commit()
    return Envelope(data={"status": "queued", "id": str(job.id)})


@router.post("/purge", response_model=Envelope[dict[str, int]])
async def run_purge_now(user: Admin, session: SessionDep) -> Envelope[dict[str, int]]:
    counts = await purge_expired_data(session)
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=user.id,
        action="privacy_purge_manual",
        entity="system",
        entity_id=None,
        details=counts,
    )
    await session.commit()
    return Envelope(data=counts)


@router.get("/invariants", response_model=Envelope[dict[str, Any]])
async def check_system_invariants(_user: Admin, session: SessionDep) -> Envelope[dict[str, Any]]:
    if get_settings().app_env != "test":
        raise AppError("not_found", "Not found.", 404)
    violations = await check_invariants(session)
    return Envelope(data={"ok": not violations, "violations": violations})
