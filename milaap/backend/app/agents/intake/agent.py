"""Intake Agent specification and durable job handler with advisory lock & debounce."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.intake.fallback import run_intake_fallback
from app.agents.intake.prompts import INTAKE_SYSTEM_PROMPT, build_intake_messages
from app.agents.intake.tools import INTAKE_TOOLS
from app.agents.llm import ModelClient
from app.agents.runtime import AgentSpec, RunOutcome, run_agent
from app.core.config import Settings, get_settings
from app.db.session import get_sessionmaker
from app.models.agent import AgentName
from app.models.job import Job, JobStatus
from app.models.message import Message
from app.models.missing_report import CaseStatus, MissingReport
from app.services import jobs
from app.worker.registry import job_handler

INTAKE_ALLOWED_STATUSES = frozenset({CaseStatus.RECEIVED, CaseStatus.NEEDS_INFO})


def build_intake_spec(settings: Settings | None = None) -> AgentSpec:
    cfg = settings or get_settings()
    return AgentSpec(
        name=AgentName.INTAKE,
        system_prompt=INTAKE_SYSTEM_PROMPT,
        tools=INTAKE_TOOLS,
        max_steps=cfg.agent_max_steps,
        terminal_tools=frozenset({"escalate", "finish"}),
        allowed_statuses=INTAKE_ALLOWED_STATUSES,
        fallback_handler=run_intake_fallback,
    )


def _advisory_lock_key(case_id: uuid.UUID) -> int:
    # Signed 64-bit integer key derived from the case UUID.
    return int.from_bytes(case_id.bytes[:8], "big", signed=True)


async def _has_newer_queued_job(
    session: AsyncSession, case_id: uuid.UUID, current_enqueued_at: str | None
) -> bool:
    if not current_enqueued_at:
        return False
    rows = (
        (
            await session.execute(
                select(Job.payload).where(
                    Job.type == "intake.process",
                    Job.status == JobStatus.QUEUED,
                    Job.payload["case_id"].astext == str(case_id),
                )
            )
        )
        .scalars()
        .all()
    )
    return any(str(payload.get("enqueued_at", "")) > current_enqueued_at for payload in rows)


async def process_intake(
    case_id: uuid.UUID,
    *,
    trigger: str,
    model_client: ModelClient | None = None,
    settings: Settings | None = None,
) -> RunOutcome:
    """Run the Intake Agent for a single case."""
    cfg = settings or get_settings()
    sessionmaker = get_sessionmaker()
    async with sessionmaker() as session:
        report = await session.get(MissingReport, case_id)
        if report is None:
            raise RuntimeError(f"MissingReport {case_id} not found")
        messages = list(
            (
                await session.execute(
                    select(Message)
                    .where(Message.missing_report_id == case_id)
                    .order_by(Message.created_at)
                )
            )
            .scalars()
            .all()
        )
        initial_messages = build_intake_messages(
            report, messages, max_followups=cfg.intake_max_followups
        )

    spec = build_intake_spec(cfg)
    return await run_agent(
        spec,
        case_id=case_id,
        trigger=trigger,
        initial_messages=initial_messages,
        sessionmaker=sessionmaker,
        model_client=model_client,
        settings=cfg,
    )


@job_handler("intake.process")
async def intake_process_handler(payload: dict[str, Any], session: AsyncSession) -> None:
    case_id = uuid.UUID(str(payload["case_id"]))
    enqueued_at = str(payload.get("enqueued_at") or "") or None
    if await _has_newer_queued_job(session, case_id, enqueued_at):
        return

    lock_key = _advisory_lock_key(case_id)
    acquired = await session.scalar(
        text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": lock_key}
    )
    if not acquired:
        await jobs.enqueue(
            session,
            "intake.process",
            payload,
            run_after=datetime.now(UTC) + timedelta(seconds=10),
        )
        return

    report = await session.get(MissingReport, case_id)
    if report is None or report.status not in INTAKE_ALLOWED_STATUSES:
        return

    trigger = str(payload.get("trigger") or "job:intake.process")
    await process_intake(case_id, trigger=trigger)
