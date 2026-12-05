"""Scoped tools for the Verification Agent.

No tool accepts a case_id, candidate_id, person_id, or phone number; scope comes strictly
from AgentContext.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.runtime import AgentContext, Tool, ToolResult
from app.agents.verification.guards import LeakCheckContext, check_question_leak
from app.models.agent import AgentStepKind, MatchCandidate, MatchStatus
from app.models.camp import Camp
from app.models.contact import Contact
from app.models.enums import ActorType
from app.models.found_person import FoundPerson
from app.models.message import Message, MessageDirection, MessagePurpose
from app.models.missing_report import CaseStatus, MissingReport
from app.models.private_fact import PrivateFact
from app.models.verification import Verification, VerificationResult
from app.services.audit import record_audit
from app.services.event_bus import event_bus
from app.services.messaging import queue_sms
from app.services.sms_templates import is_gsm7, sms_segments
from app.services.verification import grade_claim, reject_candidate_and_advance

MAX_QUESTIONS_PER_CANDIDATE = 2
VerificationFinishOutcome = Literal["waiting_for_reply", "proposed", "rejected", "escalated"]


class RecordPlanArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    steps: list[str] = Field(min_length=1, max_length=6)


class ChooseFactArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fact_id: uuid.UUID
    reason: str = Field(min_length=1, max_length=240)


class SendVerificationQuestionArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=160)


class ExtractClaimArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claimed_value: str = Field(min_length=1, max_length=120)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: str = Field(min_length=1, max_length=240)


class SubmitForGradingArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProposeMatchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(min_length=1, max_length=300)


class RejectCandidateArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=1, max_length=300)


class EscalateArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=1, max_length=300)


class FinishArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: VerificationFinishOutcome
    note: str = Field(min_length=1, max_length=300)


def _candidate_id(ctx: AgentContext) -> uuid.UUID:
    raw = ctx.guard_state.extra.get("candidate_id")
    if not raw:
        raise RuntimeError("Verification run missing candidate_id in guard_state.extra")
    return raw if isinstance(raw, uuid.UUID) else uuid.UUID(str(raw))


async def _record_plan(
    ctx: AgentContext, args: RecordPlanArgs, session: AsyncSession
) -> ToolResult:
    ctx.guard_state.has_plan = True
    await ctx.recorder.record(
        AgentStepKind.PLAN,
        "plan",
        {"steps": args.steps},
        session=session,
    )
    return ToolResult(ok=True, data={"steps": args.steps})


async def _choose_fact(
    ctx: AgentContext, args: ChooseFactArgs, session: AsyncSession
) -> ToolResult:
    candidate = await session.get(MatchCandidate, _candidate_id(ctx))
    if candidate is None:
        return ToolResult(ok=False, blocked=True, error="candidate_not_found")

    fact = await session.get(PrivateFact, args.fact_id)
    if fact is None or fact.found_person_id != candidate.found_person_id:
        return ToolResult(
            ok=False,
            blocked=True,
            error="unknown_fact_id: fact_id is not in the offered list for this candidate.",
        )

    used_fact_ids = set(
        (
            await session.execute(
                select(Verification.private_fact_id).where(
                    Verification.match_candidate_id == candidate.id
                )
            )
        )
        .scalars()
        .all()
    )
    if fact.id in used_fact_ids:
        return ToolResult(
            ok=False,
            blocked=True,
            error="fact_already_used: this fact was already used for this candidate.",
        )

    ctx.guard_state.extra["chosen_fact_id"] = str(fact.id)
    return ToolResult(ok=True, data={"fact_id": str(fact.id), "topic": fact.topic})


async def _send_verification_question(
    ctx: AgentContext, args: SendVerificationQuestionArgs, session: AsyncSession
) -> ToolResult:
    chosen_fact_raw = ctx.guard_state.extra.get("chosen_fact_id")
    if not chosen_fact_raw:
        return ToolResult(
            ok=False,
            blocked=True,
            error="no_fact_chosen: call choose_fact before send_verification_question.",
        )

    if not is_gsm7(args.text) or sms_segments(args.text) != 1:
        return ToolResult(
            ok=False,
            blocked=True,
            error="invalid_sms: question must be GSM-7 only and fit in 1 segment (<= 160 chars).",
        )

    candidate = await session.get(MatchCandidate, _candidate_id(ctx), with_for_update=True)
    report = await session.get(MissingReport, ctx.case_id, with_for_update=True)
    if candidate is None or report is None:
        return ToolResult(ok=False, blocked=True, error="candidate_or_case_not_found")

    contact = await session.get(Contact, report.contact_id)
    if contact is None or contact.opted_out:
        return ToolResult(
            ok=False,
            blocked=True,
            error="contact_opted_out: reporter opted out; cannot send SMS.",
        )

    existing_count = len(
        (
            await session.execute(
                select(Verification.id).where(Verification.match_candidate_id == candidate.id)
            )
        )
        .scalars()
        .all()
    )
    if existing_count >= MAX_QUESTIONS_PER_CANDIDATE:
        return ToolResult(
            ok=False,
            blocked=True,
            error="max_questions_reached: at most 2 verification questions per candidate.",
        )

    person = await session.get(FoundPerson, candidate.found_person_id)
    assert person is not None
    camp = await session.get(Camp, person.camp_id)
    assert camp is not None

    leak = check_question_leak(
        args.text,
        LeakCheckContext(
            camp_name=camp.name,
            camp_district=camp.district,
            ref_no=person.ref_no,
            found_name=person.name,
            found_village=person.stated_village,
            report_name=report.name,
            report_village=report.origin_village,
        ),
    )
    if not leak.allowed:
        await ctx.recorder.record(
            AgentStepKind.GUARD,
            "leak_check",
            {"reason": leak.reason, "question_preview": args.text[:80]},
            session=session,
        )
        return ToolResult(
            ok=False,
            blocked=True,
            error=f"{leak.reason} Please rephrase without revealing any found-person or camp info.",
        )

    now = datetime.now(UTC)
    message = await queue_sms(
        session,
        contact,
        report,
        args.text,
        MessagePurpose.VERIFICATION,
    )
    verification = Verification(
        match_candidate_id=candidate.id,
        private_fact_id=uuid.UUID(str(chosen_fact_raw)),
        question_text=args.text,
        question_message_id=message.id,
        result=VerificationResult.PENDING,
        asked_at=now,
        expires_at=now + timedelta(hours=ctx.settings.verification_expiry_hours),
    )
    session.add(verification)
    candidate.status = MatchStatus.VERIFYING
    report.status = CaseStatus.VERIFYING
    await session.flush()
    ctx.guard_state.extra.pop("chosen_fact_id", None)

    await event_bus.publish("match.updated", case_id=report.id, status=report.status.value)
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
    return ToolResult(
        ok=True,
        data={
            "verification_id": str(verification.id),
            "message_id": str(message.id),
            "questions_asked": existing_count + 1,
        },
    )


async def _extract_claim(
    ctx: AgentContext, args: ExtractClaimArgs, session: AsyncSession
) -> ToolResult:
    if ctx.guard_state.extra.get("mode") != "reply":
        return ToolResult(
            ok=False,
            blocked=True,
            error="invalid_mode: extract_claim is only allowed during verify.process_reply.",
        )

    candidate_id = _candidate_id(ctx)
    pending = (
        await session.execute(
            select(Verification)
            .where(
                Verification.match_candidate_id == candidate_id,
                Verification.result == VerificationResult.PENDING,
            )
            .order_by(Verification.asked_at.desc())
            .limit(1)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if pending is None:
        return ToolResult(
            ok=False,
            blocked=True,
            error="no_pending_verification: no pending verification question to extract against.",
        )

    pending.claimed_value = args.claimed_value.strip()
    if pending.reply_message_id is None:
        latest_in = (
            await session.execute(
                select(Message.id)
                .where(
                    Message.missing_report_id == ctx.case_id,
                    Message.direction == MessageDirection.IN,
                )
                .order_by(Message.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if latest_in is not None:
            pending.reply_message_id = latest_in

    await session.flush()
    ctx.guard_state.extra["extracted_verification_id"] = str(pending.id)
    return ToolResult(
        ok=True,
        data={"verification_id": str(pending.id), "claimed_value": pending.claimed_value},
    )


async def _submit_for_grading(
    ctx: AgentContext, _args: SubmitForGradingArgs, session: AsyncSession
) -> ToolResult:
    ver_id_raw = ctx.guard_state.extra.get("extracted_verification_id")
    if not ver_id_raw:
        return ToolResult(
            ok=False,
            blocked=True,
            error="no_extracted_claim: call extract_claim before submit_for_grading.",
        )

    verification = await session.get(
        Verification, uuid.UUID(str(ver_id_raw)), with_for_update=True
    )
    if verification is None or not verification.claimed_value:
        return ToolResult(
            ok=False,
            blocked=True,
            error="no_extracted_claim: claimed_value is missing.",
        )

    fact = await session.get(PrivateFact, verification.private_fact_id)
    if fact is None:
        return ToolResult(ok=False, blocked=True, error="fact_not_found")

    grade = grade_claim(verification.claimed_value, fact)
    verification.result = grade
    verification.graded_at = datetime.now(UTC)
    await session.flush()
    ctx.guard_state.extra.pop("extracted_verification_id", None)
    return ToolResult(ok=True, data={"grade": grade.value})


async def _propose_match(
    ctx: AgentContext, args: ProposeMatchArgs, session: AsyncSession
) -> ToolResult:
    candidate = await session.get(MatchCandidate, _candidate_id(ctx), with_for_update=True)
    report = await session.get(MissingReport, ctx.case_id, with_for_update=True)
    if candidate is None or report is None:
        return ToolResult(ok=False, blocked=True, error="candidate_or_case_not_found")

    has_match = (
        await session.execute(
            select(Verification.id).where(
                Verification.match_candidate_id == candidate.id,
                Verification.result == VerificationResult.MATCH,
            )
        )
    ).scalar_one_or_none()
    if has_match is None:
        return ToolResult(
            ok=False,
            blocked=True,
            error="match_grade_required: propose_match requires a 'match' grade on this candidate.",
        )

    candidate.status = MatchStatus.VERIFIED
    report.status = CaseStatus.AWAITING_APPROVAL
    await record_audit(
        session,
        actor_type=ActorType.AGENT,
        actor_id=None,
        action="match_proposed_for_approval",
        entity="match_candidate",
        entity_id=candidate.id,
        details={"summary": args.summary, "run_id": str(ctx.run_id)},
    )
    await session.flush()
    await event_bus.publish(
        "approval.requested", case_id=report.id, candidate_id=str(candidate.id)
    )
    await event_bus.publish("match.updated", case_id=report.id, status=report.status.value)
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
    return ToolResult(
        ok=True,
        data={"candidate_status": candidate.status.value, "case_status": report.status.value},
    )


async def _reject_candidate(
    ctx: AgentContext, args: RejectCandidateArgs, session: AsyncSession
) -> ToolResult:
    candidate = await session.get(MatchCandidate, _candidate_id(ctx), with_for_update=True)
    report = await session.get(MissingReport, ctx.case_id, with_for_update=True)
    if candidate is None or report is None:
        return ToolResult(ok=False, blocked=True, error="candidate_or_case_not_found")

    results = list(
        (
            await session.execute(
                select(Verification.result).where(Verification.match_candidate_id == candidate.id)
            )
        )
        .scalars()
        .all()
    )
    has_no_match = VerificationResult.NO_MATCH in results
    partial_count = sum(1 for r in results if r == VerificationResult.PARTIAL)
    if not has_no_match and partial_count < 2:
        return ToolResult(
            ok=False,
            blocked=True,
            error="rejection_not_justified: reject_candidate requires a no_match or two partial grades.",
        )

    next_status = await reject_candidate_and_advance(
        session,
        candidate,
        report,
        actor_type=ActorType.AGENT,
        actor_id=None,
        reason=args.reason,
    )
    return ToolResult(
        ok=True,
        data={"candidate_status": candidate.status.value, "case_status": next_status.value},
    )


async def _escalate(ctx: AgentContext, args: EscalateArgs, session: AsyncSession) -> ToolResult:
    report = await session.get(MissingReport, ctx.case_id, with_for_update=True)
    assert report is not None
    report.status = CaseStatus.ESCALATED
    await record_audit(
        session,
        actor_type=ActorType.AGENT,
        actor_id=None,
        action="case_escalated",
        entity="case",
        entity_id=report.id,
        details={"reason": args.reason, "run_id": str(ctx.run_id)},
    )
    await session.flush()
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
    return ToolResult(ok=True, terminal=True, data={"status": report.status.value})


async def _finish(ctx: AgentContext, args: FinishArgs, session: AsyncSession) -> ToolResult:
    candidate = await session.get(MatchCandidate, _candidate_id(ctx))
    report = await session.get(MissingReport, ctx.case_id)
    assert candidate is not None and report is not None

    if args.outcome == "waiting_for_reply":
        pending = (
            await session.execute(
                select(Verification.id).where(
                    Verification.match_candidate_id == candidate.id,
                    Verification.result == VerificationResult.PENDING,
                )
            )
        ).scalar_one_or_none()
        if report.status != CaseStatus.VERIFYING or pending is None:
            return ToolResult(
                ok=False,
                blocked=True,
                error="outcome_mismatch: waiting_for_reply requires a pending verification and verifying status.",
            )
    elif args.outcome == "proposed":
        if (
            candidate.status != MatchStatus.VERIFIED
            or report.status != CaseStatus.AWAITING_APPROVAL
        ):
            return ToolResult(
                ok=False,
                blocked=True,
                error="outcome_mismatch: proposed requires candidate=verified and case=awaiting_approval.",
            )
    elif args.outcome == "rejected":
        if candidate.status != MatchStatus.REJECTED:
            return ToolResult(
                ok=False,
                blocked=True,
                error="outcome_mismatch: rejected requires candidate=rejected.",
            )
    elif args.outcome == "escalated":
        if report.status != CaseStatus.ESCALATED:
            return ToolResult(
                ok=False,
                blocked=True,
                error="outcome_mismatch: escalated requires case=escalated.",
            )

    return ToolResult(
        ok=True,
        terminal=True,
        data={"outcome": args.outcome, "note": args.note, "status": report.status.value},
    )


VERIFICATION_TOOLS: tuple[Tool, ...] = (
    Tool(
        name="record_plan",
        description="Record your short step-by-step plan before taking any other action.",
        args_model=RecordPlanArgs,
        handler=_record_plan,
    ),
    Tool(
        name="choose_fact",
        description="Select one of the offered private-fact topics to ask about next.",
        args_model=ChooseFactArgs,
        handler=_choose_fact,
    ),
    Tool(
        name="send_verification_question",
        description="Send a short, kind Roman Urdu verification question SMS (GSM-7, <=160 chars).",
        args_model=SendVerificationQuestionArgs,
        handler=_send_verification_question,
        writes=True,
        sends_message=True,
    ),
    Tool(
        name="extract_claim",
        description="Store the family's claimed answer from their latest reply.",
        args_model=ExtractClaimArgs,
        handler=_extract_claim,
        writes=True,
    ),
    Tool(
        name="submit_for_grading",
        description="Submit the extracted claim for deterministic grading against the private fact.",
        args_model=SubmitForGradingArgs,
        handler=_submit_for_grading,
        writes=True,
    ),
    Tool(
        name="propose_match",
        description="Propose the verified candidate for coordinator approval (only after a match grade).",
        args_model=ProposeMatchArgs,
        handler=_propose_match,
        writes=True,
    ),
    Tool(
        name="reject_candidate",
        description="Reject the candidate after a no_match or two partial grades and advance.",
        args_model=RejectCandidateArgs,
        handler=_reject_candidate,
        writes=True,
    ),
    Tool(
        name="escalate",
        description="Escalate the case to a coordinator when verification cannot proceed.",
        args_model=EscalateArgs,
        handler=_escalate,
        writes=True,
    ),
    Tool(
        name="finish",
        description="End this verification run with an outcome matching the current state.",
        args_model=FinishArgs,
        handler=_finish,
    ),
)
