"""Scoped tools for the Intake Agent.

No tool accepts a case_id, phone number or user_id; scope comes strictly from AgentContext.
"""

from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.runtime import AgentContext, Tool, ToolResult
from app.models.agent import AgentRun, AgentStep, AgentStepKind
from app.models.contact import Contact
from app.models.enums import ActorType, Sex
from app.models.message import MessagePurpose
from app.models.missing_report import CaseStatus, MissingReport
from app.services import jobs, names
from app.services.audit import record_audit
from app.services.event_bus import event_bus
from app.services.messaging import queue_sms
from app.services.sms_templates import is_gsm7, sms_segments

QuestionKey = Literal["name", "age", "sex", "origin", "last_seen", "appearance"]
FinishOutcome = Literal["ready_for_search", "waiting_for_reply", "escalated"]


class RecordPlanArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    steps: list[str] = Field(min_length=1, max_length=6)


class UpdateReportArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, max_length=120)
    age_years: int | None = Field(default=None, ge=0, le=100)
    sex: Sex | None = None
    origin_village: str | None = Field(default=None, max_length=120)
    origin_district: str | None = Field(default=None, max_length=120)
    last_seen_place: str | None = Field(default=None, max_length=240)
    last_seen_at: datetime | date | None = None
    clothing: str | None = Field(default=None, max_length=1000)
    marks: str | None = Field(default=None, max_length=1000)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: dict[str, str] = Field(default_factory=dict)

    @field_validator("last_seen_at")
    @classmethod
    def _not_future(cls, value: datetime | date | None) -> datetime | None:
        if value is None:
            return None
        dt = (
            datetime(value.year, value.month, value.day, tzinfo=UTC)
            if isinstance(value, date) and not isinstance(value, datetime)
            else (value.replace(tzinfo=UTC) if value.tzinfo is None else value)
        )
        if dt > datetime.now(UTC):
            raise ValueError("last_seen_at cannot be in the future")
        return dt


class AskFollowupArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_key: QuestionKey
    text: str = Field(min_length=1, max_length=160)


class MarkReadyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(min_length=1, max_length=300)


class EscalateArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=1, max_length=300)


class FinishArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: FinishOutcome
    note: str = Field(min_length=1, max_length=300)


def has_minimum_search_fields(report: MissingReport) -> tuple[bool, list[str]]:
    """Return whether the report has enough information to start matching, plus missing groups."""
    missing: list[str] = []
    has_identity = bool(report.name and report.name.strip()) or (
        report.age_years is not None and report.sex != Sex.UNKNOWN
    )
    if not has_identity:
        missing.append("name (or both age and sex)")
    has_origin = bool(
        (report.origin_village and report.origin_village.strip())
        or (report.origin_district and report.origin_district.strip())
    )
    if not has_origin:
        missing.append("origin village or district")
    has_context = bool(
        (report.clothing and report.clothing.strip())
        or (report.marks and report.marks.strip())
        or (report.last_seen_place and report.last_seen_place.strip())
    )
    if not has_context:
        missing.append("clothing, marks, or last-seen place")
    return not missing, missing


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


async def _update_report(
    ctx: AgentContext, args: UpdateReportArgs, session: AsyncSession
) -> ToolResult:
    report = await session.get(MissingReport, ctx.case_id, with_for_update=True)
    assert report is not None
    staff_edited = set(report.edited_by_staff or [])
    candidate_fields = (
        "name",
        "age_years",
        "sex",
        "origin_village",
        "origin_district",
        "last_seen_place",
        "last_seen_at",
        "clothing",
        "marks",
    )
    updated: list[str] = []
    skipped: list[str] = []
    for field in candidate_fields:
        value = getattr(args, field)
        if value is None:
            continue
        if field in staff_edited:
            skipped.append(field)
            continue
        setattr(report, field, value)
        updated.append(field)
        if field == "name" and isinstance(value, str):
            report.name_variants = names.name_variants(value)

    report.extraction_confidence = args.confidence
    await session.flush()
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
    return ToolResult(
        ok=True,
        data={
            "updated_fields": updated,
            "skipped_staff_edited": skipped,
            "confidence": args.confidence,
        },
    )


async def _already_asked_key(session: AsyncSession, case_id: object, key: str) -> bool:
    rows = (
        (
            await session.execute(
                select(AgentStep.payload)
                .join(AgentRun, AgentRun.id == AgentStep.run_id)
                .where(
                    AgentRun.missing_report_id == case_id,
                    AgentStep.kind == AgentStepKind.TOOL_RESULT,
                    AgentStep.name == "ask_followup",
                )
            )
        )
        .scalars()
        .all()
    )
    return any(payload.get("question_key") == key and payload.get("ok") is True for payload in rows)


async def _ask_followup(
    ctx: AgentContext, args: AskFollowupArgs, session: AsyncSession
) -> ToolResult:
    report = await session.get(MissingReport, ctx.case_id, with_for_update=True)
    assert report is not None
    contact = await session.get(Contact, report.contact_id)
    assert contact is not None

    if contact.opted_out:
        return ToolResult(
            ok=False,
            blocked=True,
            error="contact_opted_out: reporter opted out; cannot send SMS.",
        )

    if report.followups_asked >= ctx.settings.intake_max_followups:
        return ToolResult(
            ok=False,
            blocked=True,
            error=(
                "followup_limit_reached: ask no more questions; "
                "call mark_ready_for_search or escalate."
            ),
        )

    if args.question_key in ctx.guard_state.asked_question_keys or await _already_asked_key(
        session, ctx.case_id, args.question_key
    ):
        return ToolResult(
            ok=False,
            blocked=True,
            error=f"duplicate_question_key: '{args.question_key}' was already asked on this case.",
        )

    if not is_gsm7(args.text) or sms_segments(args.text) != 1:
        return ToolResult(
            ok=False,
            blocked=True,
            error=(
                "invalid_sms_format: text must be GSM-7 only and fit in 1 SMS segment "
                "(<=160 chars)."
            ),
        )

    message = await queue_sms(session, contact, report, args.text, MessagePurpose.FOLLOWUP)
    report.followups_asked += 1
    report.status = CaseStatus.NEEDS_INFO
    ctx.guard_state.followups_sent_this_run += 1
    ctx.guard_state.asked_question_keys.add(args.question_key)
    await session.flush()
    await event_bus.publish("message.created", case_id=report.id, message_id=message.id)
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
    return ToolResult(
        ok=True,
        data={
            "question_key": args.question_key,
            "message_id": str(message.id),
            "followups_asked": report.followups_asked,
        },
    )


async def _mark_ready_for_search(
    ctx: AgentContext, args: MarkReadyArgs, session: AsyncSession
) -> ToolResult:
    report = await session.get(MissingReport, ctx.case_id, with_for_update=True)
    assert report is not None
    ok, missing = has_minimum_search_fields(report)
    if not ok:
        return ToolResult(
            ok=False,
            blocked=True,
            error=f"missing_required_fields: still missing {', '.join(missing)}.",
        )

    report.status = CaseStatus.SEARCHING
    await jobs.enqueue(session, "match.run", {"case_id": str(report.id)})
    await record_audit(
        session,
        actor_type=ActorType.AGENT,
        actor_id=None,
        action="case_ready_for_search",
        entity="case",
        entity_id=report.id,
        details={"summary": args.summary, "run_id": str(ctx.run_id)},
    )
    await session.flush()
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
    return ToolResult(ok=True, data={"status": report.status.value, "summary": args.summary})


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
    return ToolResult(
        ok=True, terminal=True, data={"status": report.status.value, "reason": args.reason}
    )


async def _finish(ctx: AgentContext, args: FinishArgs, session: AsyncSession) -> ToolResult:
    report = await session.get(MissingReport, ctx.case_id)
    assert report is not None
    if args.outcome == "ready_for_search" and report.status != CaseStatus.SEARCHING:
        return ToolResult(
            ok=False,
            blocked=True,
            error=(
                f"outcome_status_mismatch: outcome 'ready_for_search' requires status 'searching', "
                f"but case is '{report.status.value}'."
            ),
        )
    if args.outcome == "waiting_for_reply" and (
        report.status != CaseStatus.NEEDS_INFO or ctx.guard_state.followups_sent_this_run == 0
    ):
        return ToolResult(
            ok=False,
            blocked=True,
            error=(
                "outcome_status_mismatch: outcome 'waiting_for_reply' requires sending a "
                "follow-up in this run and status 'needs_info'."
            ),
        )
    if args.outcome == "escalated" and report.status != CaseStatus.ESCALATED:
        return ToolResult(
            ok=False,
            blocked=True,
            error=(
                f"outcome_status_mismatch: outcome 'escalated' requires status 'escalated', "
                f"but case is '{report.status.value}'."
            ),
        )
    return ToolResult(ok=True, terminal=True, data={"outcome": args.outcome, "note": args.note})


INTAKE_TOOLS: tuple[Tool, ...] = (
    Tool(
        name="record_plan",
        description="Record your 1-6 step plan before calling any other tool.",
        args_model=RecordPlanArgs,
        handler=_record_plan,
        writes=False,
    ),
    Tool(
        name="update_report",
        description="Save extracted missing-person details to the report.",
        args_model=UpdateReportArgs,
        handler=_update_report,
        writes=True,
    ),
    Tool(
        name="ask_followup",
        description="Send one polite Roman Urdu SMS follow-up question for a missing field.",
        args_model=AskFollowupArgs,
        handler=_ask_followup,
        writes=True,
        sends_message=True,
    ),
    Tool(
        name="mark_ready_for_search",
        description="Mark the report ready for matching once minimum fields are complete.",
        args_model=MarkReadyArgs,
        handler=_mark_ready_for_search,
        writes=True,
    ),
    Tool(
        name="escalate",
        description="Escalate the case to a human coordinator when it cannot be completed.",
        args_model=EscalateArgs,
        handler=_escalate,
        writes=True,
    ),
    Tool(
        name="finish",
        description="End the run with an outcome matching the current case status.",
        args_model=FinishArgs,
        handler=_finish,
        writes=False,
    ),
)
