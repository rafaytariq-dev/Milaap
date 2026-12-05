"""Read and trigger services for agent runs and match candidates."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.agent import AgentRun, AgentStep, MatchCandidate, MatchStatus
from app.models.camp import Camp
from app.models.enums import ActorType
from app.models.found_person import FoundPerson
from app.models.missing_report import MissingReport
from app.schemas.agents import (
    AgentRunDetailOut,
    AgentRunOut,
    AgentStepOut,
    CandidateFoundPersonOut,
    EnqueuedJobOut,
    FactorScoreOut,
    MatchCandidateOut,
)
from app.schemas.auth import CurrentUser
from app.services import jobs
from app.services.audit import record_audit


async def _require_case(session: AsyncSession, case_id: uuid.UUID) -> MissingReport:
    report = await session.get(MissingReport, case_id)
    if report is None:
        raise AppError("not_found", "Case not found.", 404)
    return report


async def list_case_runs(session: AsyncSession, case_id: uuid.UUID) -> list[AgentRunOut]:
    await _require_case(session, case_id)
    step_counts = (
        select(AgentStep.run_id, func.count(AgentStep.id).label("cnt"))
        .group_by(AgentStep.run_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(AgentRun, func.coalesce(step_counts.c.cnt, 0))
            .outerjoin(step_counts, step_counts.c.run_id == AgentRun.id)
            .where(AgentRun.missing_report_id == case_id)
            .order_by(AgentRun.started_at.desc())
        )
    ).all()
    return [
        AgentRunOut(
            id=run.id,
            agent=run.agent,
            missing_report_id=run.missing_report_id,
            trigger=run.trigger,
            status=run.status,
            provider=run.provider,
            model=run.model,
            tokens_in=run.tokens_in,
            tokens_out=run.tokens_out,
            started_at=run.started_at,
            finished_at=run.finished_at,
            error=run.error,
            step_count=int(cnt),
        )
        for run, cnt in rows
    ]


async def get_run_detail(session: AsyncSession, run_id: uuid.UUID) -> AgentRunDetailOut:
    run = await session.get(AgentRun, run_id)
    if run is None:
        raise AppError("not_found", "Agent run not found.", 404)
    steps = list(
        (
            await session.execute(
                select(AgentStep).where(AgentStep.run_id == run_id).order_by(AgentStep.seq.asc())
            )
        )
        .scalars()
        .all()
    )
    return AgentRunDetailOut(
        id=run.id,
        agent=run.agent,
        missing_report_id=run.missing_report_id,
        trigger=run.trigger,
        status=run.status,
        provider=run.provider,
        model=run.model,
        tokens_in=run.tokens_in,
        tokens_out=run.tokens_out,
        started_at=run.started_at,
        finished_at=run.finished_at,
        error=run.error,
        step_count=len(steps),
        steps=[AgentStepOut.model_validate(step) for step in steps],
    )


async def list_case_candidates(
    session: AsyncSession, case_id: uuid.UUID
) -> list[MatchCandidateOut]:
    await _require_case(session, case_id)
    rows = (
        await session.execute(
            select(MatchCandidate, FoundPerson, Camp.name)
            .join(FoundPerson, FoundPerson.id == MatchCandidate.found_person_id)
            .join(Camp, Camp.id == FoundPerson.camp_id)
            .where(
                MatchCandidate.missing_report_id == case_id,
                MatchCandidate.status != MatchStatus.SUPERSEDED,
            )
            .order_by(MatchCandidate.score.desc())
        )
    ).all()
    return [
        MatchCandidateOut(
            id=cand.id,
            found_person_id=cand.found_person_id,
            score=float(cand.score),
            factors={k: FactorScoreOut.model_validate(v) for k, v in (cand.factors or {}).items()},
            status=cand.status,
            created_at=cand.created_at,
            updated_at=cand.updated_at,
            found_person=CandidateFoundPersonOut(
                id=person.id,
                ref_no=person.ref_no,
                name=person.name,
                approx_age=person.approx_age,
                age_is_estimate=person.age_is_estimate,
                sex=person.sex,
                camp_id=person.camp_id,
                camp_name=camp_name,
                clothing=person.clothing,
                marks=person.marks,
                status=person.status,
            ),
        )
        for cand, person, camp_name in rows
    ]


async def rerun_intake(
    session: AsyncSession, actor: CurrentUser, case_id: uuid.UUID
) -> EnqueuedJobOut:
    report = await _require_case(session, case_id)
    job = await jobs.enqueue(
        session,
        "intake.process",
        {
            "case_id": str(report.id),
            "trigger": f"manual:{actor.id}",
            "enqueued_at": datetime.now(UTC).isoformat(),
        },
    )
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=actor.id,
        action="intake_rerun_requested",
        entity="case",
        entity_id=report.id,
        details={"job_id": str(job.id)},
    )
    await session.commit()
    return EnqueuedJobOut(job_id=job.id, type=job.type)


async def rerun_match(
    session: AsyncSession, actor: CurrentUser, case_id: uuid.UUID
) -> EnqueuedJobOut:
    report = await _require_case(session, case_id)
    job = await jobs.enqueue(
        session,
        "match.run",
        {"case_id": str(report.id)},
    )
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=actor.id,
        action="match_rerun_requested",
        entity="case",
        entity_id=report.id,
        details={"job_id": str(job.id)},
    )
    await session.commit()
    return EnqueuedJobOut(job_id=job.id, type=job.type)
