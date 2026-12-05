"""Verification Agent specification and durable job handlers."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm import ModelClient
from app.agents.runtime import AgentSpec, RunOutcome, run_agent
from app.agents.verification.prompts import VERIFICATION_SYSTEM_PROMPT, build_verification_messages
from app.agents.verification.tools import VERIFICATION_TOOLS
from app.core.config import Settings, get_settings
from app.db.session import get_sessionmaker
from app.models.agent import AgentName, MatchCandidate, MatchStatus
from app.models.job import Job, JobStatus
from app.models.message import Message
from app.models.missing_report import CaseStatus, MissingReport
from app.models.private_fact import PrivateFact
from app.models.verification import Verification, VerificationResult
from app.services import jobs
from app.services.verification import expire_pending_verifications
from app.worker.registry import job_handler

VERIFICATION_ALLOWED_STATUSES = frozenset(
    {CaseStatus.CANDIDATE_FOUND, CaseStatus.VERIFYING, CaseStatus.AWAITING_APPROVAL}
)


def build_verification_spec(settings: Settings | None = None) -> AgentSpec:
    cfg = settings or get_settings()
    return AgentSpec(
        name=AgentName.VERIFICATION,
        system_prompt=VERIFICATION_SYSTEM_PROMPT,
        tools=VERIFICATION_TOOLS,
        max_steps=cfg.agent_max_steps,
        terminal_tools=frozenset({"escalate", "finish"}),
        allowed_statuses=VERIFICATION_ALLOWED_STATUSES,
    )


def _advisory_lock_key(case_id: uuid.UUID) -> int:
    return int.from_bytes(case_id.bytes[:8], "big", signed=True)


async def _has_newer_queued_reply_job(
    session: AsyncSession, case_id: uuid.UUID, current_enqueued_at: str | None
) -> bool:
    if not current_enqueued_at:
        return False
    rows = (
        (
            await session.execute(
                select(Job.payload).where(
                    Job.type == "verify.process_reply",
                    Job.status == JobStatus.QUEUED,
                    Job.payload["case_id"].astext == str(case_id),
                )
            )
        )
        .scalars()
        .all()
    )
    return any(str(payload.get("enqueued_at", "")) > current_enqueued_at for payload in rows)


async def run_verification(
    candidate_id: uuid.UUID,
    *,
    mode: str,
    trigger: str,
    model_client: ModelClient | None = None,
    settings: Settings | None = None,
) -> RunOutcome:
    """Run the Verification Agent for a single match candidate."""
    cfg = settings or get_settings()
    sessionmaker = get_sessionmaker()
    async with sessionmaker() as session:
        candidate = await session.get(MatchCandidate, candidate_id)
        if candidate is None:
            raise RuntimeError(f"MatchCandidate {candidate_id} not found")
        report = await session.get(MissingReport, candidate.missing_report_id)
        if report is None:
            raise RuntimeError(f"MissingReport {candidate.missing_report_id} not found")

        all_facts = list(
            (
                await session.execute(
                    select(PrivateFact)
                    .where(PrivateFact.found_person_id == candidate.found_person_id)
                    .order_by(PrivateFact.created_at)
                )
            )
            .scalars()
            .all()
        )
        history = list(
            (
                await session.execute(
                    select(Verification)
                    .where(Verification.match_candidate_id == candidate.id)
                    .order_by(Verification.asked_at)
                )
            )
            .scalars()
            .all()
        )
        used_fact_ids = {v.private_fact_id for v in history}
        available_facts = [f for f in all_facts if f.id not in used_fact_ids]

        messages = list(
            (
                await session.execute(
                    select(Message)
                    .where(Message.missing_report_id == report.id)
                    .order_by(Message.created_at)
                )
            )
            .scalars()
            .all()
        )
        initial_messages = build_verification_messages(
            mode=mode,
            report=report,
            score=float(candidate.score),
            factors=candidate.factors,
            available_facts=available_facts,
            history=history,
            messages=messages,
        )

    spec = build_verification_spec(cfg)
    return await run_agent(
        spec,
        case_id=report.id,
        trigger=trigger,
        initial_messages=initial_messages,
        sessionmaker=sessionmaker,
        model_client=model_client,
        settings=cfg,
        initial_extra={"candidate_id": str(candidate.id), "mode": mode},
    )


@job_handler("verify.start")
async def verify_start_handler(payload: dict[str, Any], session: AsyncSession) -> None:
    candidate_id = uuid.UUID(str(payload["candidate_id"]))
    candidate = await session.get(MatchCandidate, candidate_id)
    if candidate is None or candidate.status not in {
        MatchStatus.PROPOSED,
        MatchStatus.VERIFYING,
        MatchStatus.VERIFIED,
    }:
        return

    lock_key = _advisory_lock_key(candidate.missing_report_id)
    acquired = await session.scalar(
        text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": lock_key}
    )
    if not acquired:
        await jobs.enqueue(
            session,
            "verify.start",
            payload,
            run_after=datetime.now(UTC) + timedelta(seconds=10),
        )
        return

    report = await session.get(MissingReport, candidate.missing_report_id)
    if report is None or report.status not in VERIFICATION_ALLOWED_STATUSES:
        return

    # Enforce at most one active verification per case.
    active_pending = (
        await session.execute(
            select(Verification.id)
            .join(MatchCandidate, MatchCandidate.id == Verification.match_candidate_id)
            .where(
                MatchCandidate.missing_report_id == report.id,
                Verification.result == VerificationResult.PENDING,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if active_pending is not None:
        return

    trigger = str(payload.get("trigger") or "job:verify.start")
    await run_verification(candidate_id, mode="start", trigger=trigger)


@job_handler("verify.process_reply")
async def verify_process_reply_handler(payload: dict[str, Any], session: AsyncSession) -> None:
    case_id = uuid.UUID(str(payload["case_id"]))
    enqueued_at = str(payload.get("enqueued_at") or "") or None
    if await _has_newer_queued_reply_job(session, case_id, enqueued_at):
        return

    lock_key = _advisory_lock_key(case_id)
    acquired = await session.scalar(
        text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": lock_key}
    )
    if not acquired:
        await jobs.enqueue(
            session,
            "verify.process_reply",
            payload,
            run_after=datetime.now(UTC) + timedelta(seconds=10),
        )
        return

    report = await session.get(MissingReport, case_id)
    if report is None or report.status != CaseStatus.VERIFYING:
        return

    candidate = (
        await session.execute(
            select(MatchCandidate)
            .join(Verification, Verification.match_candidate_id == MatchCandidate.id)
            .where(
                MatchCandidate.missing_report_id == case_id,
                Verification.result == VerificationResult.PENDING,
            )
            .order_by(Verification.asked_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if candidate is None:
        return

    trigger = str(payload.get("trigger") or "job:verify.process_reply")
    await run_verification(candidate.id, mode="reply", trigger=trigger)


@job_handler("verify.expire")
async def verify_expire_handler(_payload: dict[str, Any], session: AsyncSession) -> None:
    await expire_pending_verifications(session)
