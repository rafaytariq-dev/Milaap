"""Core agent runtime loop: planning, tool execution, guards, timeouts and fallback."""

import asyncio
import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents.guards import RunGuardState, check_tool_call, sanitize_payload
from app.agents.llm import ModelClient, ModelUnavailable, get_model, get_primary_circuit
from app.core.config import Settings, get_settings
from app.models.agent import AgentName, AgentRun, AgentRunStatus, AgentStep, AgentStepKind
from app.models.contact import Contact
from app.models.enums import ActorType
from app.models.missing_report import CaseStatus, MissingReport
from app.services.audit import record_audit
from app.services.event_bus import event_bus

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ToolResult:
    ok: bool
    data: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    blocked: bool = False
    terminal: bool = False

    def to_message_content(self) -> str:
        if self.ok:
            return json.dumps({"ok": True, **self.data}, default=str, ensure_ascii=False)
        return json.dumps(
            {"ok": False, "error": self.error or "refused", **self.data},
            default=str,
            ensure_ascii=False,
        )


@dataclass(frozen=True, slots=True)
class Tool:
    name: str
    description: str
    args_model: type[BaseModel]
    handler: Callable[["AgentContext", Any, AsyncSession], Awaitable[ToolResult]]
    writes: bool = False
    sends_message: bool = False

    def openai_schema(self) -> dict[str, Any]:
        schema = self.args_model.model_json_schema()
        schema.pop("title", None)
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": schema,
            },
        }


@dataclass(frozen=True, slots=True)
class AgentSpec:
    name: AgentName
    system_prompt: str
    tools: Sequence[Tool]
    max_steps: int
    terminal_tools: frozenset[str]
    allowed_statuses: frozenset[CaseStatus] = field(default_factory=frozenset)
    fallback_handler: (
        Callable[["AgentContext", AsyncSession], Awaitable["RunOutcome | None"]] | None
    ) = None

    @property
    def tool_map(self) -> dict[str, Tool]:
        return {tool.name: tool for tool in self.tools}

    def tool_schemas(self) -> list[dict[str, Any]]:
        return [tool.openai_schema() for tool in self.tools]


@dataclass
class RunOutcome:
    run_id: uuid.UUID
    status: AgentRunStatus
    actions_taken: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    error: str | None = None


class StepRecorder:
    """Persists agent steps in sequence and publishes live SSE events."""

    def __init__(
        self,
        run_id: uuid.UUID,
        case_id: uuid.UUID,
        sessionmaker: async_sessionmaker[AsyncSession],
        secrets: Sequence[str],
    ) -> None:
        self.run_id = run_id
        self.case_id = case_id
        self._sessionmaker = sessionmaker
        self._secrets = secrets
        self._seq = 0

    async def record(
        self,
        kind: AgentStepKind,
        name: str,
        payload: dict[str, Any],
        *,
        duration_ms: int | None = None,
        session: AsyncSession | None = None,
    ) -> AgentStep:
        self._seq += 1
        step = AgentStep(
            run_id=self.run_id,
            seq=self._seq,
            kind=kind,
            name=name,
            payload=sanitize_payload(payload, secrets=self._secrets),
            duration_ms=duration_ms,
        )
        if session is not None:
            session.add(step)
            await session.flush()
        else:
            async with self._sessionmaker() as own_session, own_session.begin():
                own_session.add(step)
        await event_bus.publish(
            "agent.step",
            case_id=self.case_id,
            run_id=self.run_id,
            kind=kind.value,
            step_name=name,
            seq=self._seq,
        )
        return step


@dataclass
class AgentContext:
    run_id: uuid.UUID
    case_id: uuid.UUID
    sessionmaker: async_sessionmaker[AsyncSession]
    settings: Settings
    recorder: StepRecorder
    guard_state: RunGuardState = field(default_factory=RunGuardState)
    contact_opted_out: bool = False
    provider: str | None = None
    model: str | None = None


async def _load_case_status(session: AsyncSession, case_id: uuid.UUID) -> tuple[CaseStatus, bool]:
    row = (
        await session.execute(
            select(MissingReport.status, Contact.opted_out)
            .join(Contact, Contact.id == MissingReport.contact_id)
            .where(MissingReport.id == case_id)
        )
    ).first()
    if row is None:
        raise RuntimeError(f"Case {case_id} not found for agent run")
    return row[0], bool(row[1])


async def _escalate_case(
    ctx: AgentContext, reason: str, *, step_kind: AgentStepKind = AgentStepKind.ERROR
) -> None:
    async with ctx.sessionmaker() as session, session.begin():
        report = await session.get(MissingReport, ctx.case_id, with_for_update=True)
        if report is not None and report.status not in {
            CaseStatus.CLOSED,
            CaseStatus.REUNITED,
            CaseStatus.ESCALATED,
        }:
            report.status = CaseStatus.ESCALATED
            await record_audit(
                session,
                actor_type=ActorType.AGENT,
                actor_id=None,
                action="case_escalated",
                entity="case",
                entity_id=report.id,
                details={"reason": reason, "run_id": str(ctx.run_id)},
            )
            await ctx.recorder.record(step_kind, "escalate", {"reason": reason}, session=session)
    await event_bus.publish("case.updated", case_id=ctx.case_id, status=CaseStatus.ESCALATED.value)


async def run_agent(
    spec: AgentSpec,
    *,
    case_id: uuid.UUID,
    trigger: str,
    initial_messages: list[dict[str, Any]],
    sessionmaker: async_sessionmaker[AsyncSession],
    model_client: ModelClient | None = None,
    settings: Settings | None = None,
    initial_extra: dict[str, Any] | None = None,
) -> RunOutcome:
    """Execute an agent run with bounded steps, wall-clock timeout, guards and fallback."""
    cfg = settings or get_settings()
    client = model_client or get_model()
    run_id = uuid.uuid4()
    secrets = [
        cfg.llm_api_key.get_secret_value(),
        cfg.jwt_secret.get_secret_value(),
        cfg.data_encryption_key.get_secret_value(),
        cfg.phone_hash_key.get_secret_value(),
    ]
    recorder = StepRecorder(run_id, case_id, sessionmaker, secrets)

    async with sessionmaker() as session, session.begin():
        _status, opted_out = await _load_case_status(session, case_id)
        hour_ago = datetime.now(UTC) - timedelta(hours=1)
        recent_runs = int(
            await session.scalar(
                select(func.count(AgentRun.id)).where(
                    AgentRun.missing_report_id == case_id,
                    AgentRun.started_at >= hour_ago,
                )
            )
            or 0
        )
        today_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        tokens_today = int(
            await session.scalar(
                select(
                    func.coalesce(func.sum(AgentRun.tokens_in + AgentRun.tokens_out), 0)
                ).where(AgentRun.started_at >= today_start)
            )
            or 0
        )
        run_row = AgentRun(
            id=run_id,
            agent=spec.name,
            missing_report_id=case_id,
            trigger=trigger,
            status=AgentRunStatus.RUNNING,
        )
        session.add(run_row)

    if tokens_today >= cfg.llm_daily_token_budget:
        get_primary_circuit().open("daily_token_budget_exceeded")

    ctx = AgentContext(
        run_id=run_id,
        case_id=case_id,
        sessionmaker=sessionmaker,
        settings=cfg,
        recorder=recorder,
        guard_state=RunGuardState(extra=dict(initial_extra or {})),
        contact_opted_out=opted_out,
    )
    if recent_runs >= cfg.llm_max_runs_per_case_per_hour:
        await _escalate_case(
            ctx,
            f"Hourly agent run limit ({cfg.llm_max_runs_per_case_per_hour}/h) reached.",
            step_kind=AgentStepKind.GUARD,
        )
        async with sessionmaker() as session, session.begin():
            row = await session.get(AgentRun, run_id)
            if row is not None:
                row.status = AgentRunStatus.ESCALATED
                row.finished_at = datetime.now(UTC)
                row.error = "hourly_case_run_limit_exceeded"
        return RunOutcome(
            run_id=run_id,
            status=AgentRunStatus.ESCALATED,
            error="hourly_case_run_limit_exceeded",
        )
    await event_bus.publish(
        "agent.run",
        case_id=case_id,
        run_id=run_id,
        agent=spec.name.value,
        status=AgentRunStatus.RUNNING.value,
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": spec.system_prompt},
        *initial_messages,
    ]
    tool_schemas = spec.tool_schemas()
    tokens_in = 0
    tokens_out = 0
    final_status = AgentRunStatus.ESCALATED
    final_error: str | None = None
    deadline = time.monotonic() + cfg.agent_run_timeout_seconds

    try:
        terminated = False
        for _step_idx in range(spec.max_steps):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                final_status = AgentRunStatus.ESCALATED
                final_error = "run_timeout_exceeded"
                await _escalate_case(ctx, "Agent run timed out.")
                terminated = True
                break

            try:
                reply = await asyncio.wait_for(
                    client.complete(messages, tool_schemas, tool_choice="required"),
                    timeout=remaining,
                )
            except TimeoutError:
                final_status = AgentRunStatus.ESCALATED
                final_error = "run_timeout_exceeded"
                await _escalate_case(ctx, "Agent run timed out.")
                terminated = True
                break
            except ModelUnavailable as exc:
                if spec.fallback_handler is not None:
                    async with sessionmaker() as fb_session, fb_session.begin():
                        await spec.fallback_handler(ctx, fb_session)
                    final_status = AgentRunStatus.FALLBACK
                    final_error = str(exc)[:500]
                else:
                    final_status = AgentRunStatus.ESCALATED
                    final_error = str(exc)[:500]
                    await _escalate_case(ctx, "Model unavailable and no fallback configured.")
                terminated = True
                break

            ctx.provider = reply.provider or ctx.provider
            ctx.model = reply.model or ctx.model
            tokens_in += reply.tokens_in
            tokens_out += reply.tokens_out

            await recorder.record(
                AgentStepKind.MODEL_OUTPUT,
                "model_output",
                {
                    "text": reply.text,
                    "tool_names": [tc.name for tc in reply.tool_calls],
                    "model": reply.model,
                    "provider": reply.provider,
                    "tokens_in": reply.tokens_in,
                    "tokens_out": reply.tokens_out,
                },
                duration_ms=reply.latency_ms,
            )

            assistant_msg: dict[str, Any] = {
                "role": "assistant",
                "content": reply.text or "",
            }
            if reply.tool_calls:
                assistant_msg["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": tc.arguments_json},
                    }
                    for tc in reply.tool_calls
                ]
            messages.append(assistant_msg)

            if not reply.tool_calls:
                await recorder.record(
                    AgentStepKind.GUARD,
                    "tool_required",
                    {"reason": "model returned text without a tool call"},
                )
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "You must call one of the available tools (starting with record_plan "
                            "if you have not planned yet). Do not reply with plain text only."
                        ),
                    }
                )
                continue

            for tc in reply.tool_calls:
                async with sessionmaker() as status_session:
                    current_status, opted_out = await _load_case_status(status_session, case_id)
                ctx.contact_opted_out = opted_out

                decision, tool = check_tool_call(
                    spec,
                    ctx,
                    ctx.guard_state,
                    tc.name,
                    tc.arguments_json,
                    current_status=current_status,
                )
                if not decision.allowed or tool is None or decision.parsed_args is None:
                    reason = decision.reason or "blocked by guard"
                    await recorder.record(
                        AgentStepKind.GUARD,
                        tc.name,
                        {"reason": reason, "arguments": tc.arguments_json},
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": json.dumps({"ok": False, "error": reason}),
                        }
                    )
                    continue

                await recorder.record(
                    AgentStepKind.TOOL_CALL,
                    tool.name,
                    decision.parsed_args.model_dump(mode="json"),
                )
                t_started = time.perf_counter()
                async with sessionmaker() as tool_session, tool_session.begin():
                    result = await tool.handler(ctx, decision.parsed_args, tool_session)
                t_ms = round((time.perf_counter() - t_started) * 1000)

                if result.blocked:
                    await recorder.record(
                        AgentStepKind.GUARD,
                        tool.name,
                        {"reason": result.error or "refused", **result.data},
                        duration_ms=t_ms,
                    )
                else:
                    if tool.writes:
                        ctx.guard_state.actions_taken += 1
                    await recorder.record(
                        AgentStepKind.TOOL_RESULT,
                        tool.name,
                        {"ok": result.ok, "error": result.error, **result.data},
                        duration_ms=t_ms,
                    )

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result.to_message_content(),
                    }
                )

                if result.ok and (result.terminal or tool.name in spec.terminal_tools):
                    async with sessionmaker() as end_session:
                        end_status, _ = await _load_case_status(end_session, case_id)
                    final_status = (
                        AgentRunStatus.ESCALATED
                        if end_status == CaseStatus.ESCALATED
                        else AgentRunStatus.SUCCEEDED
                    )
                    terminated = True
                    break

            if terminated:
                break

        if not terminated:
            final_status = AgentRunStatus.ESCALATED
            final_error = "max_steps_reached"
            await _escalate_case(ctx, f"Agent reached max_steps ({spec.max_steps}).")

    except Exception as exc:
        logger.exception("agent run failed", extra={"run_id": str(run_id), "case_id": str(case_id)})
        final_status = AgentRunStatus.FAILED
        final_error = f"{type(exc).__name__}: {exc}"[:500]
        await recorder.record(
            AgentStepKind.ERROR,
            "unexpected_error",
            {"error": final_error},
        )
        await _escalate_case(ctx, f"Unexpected agent error: {type(exc).__name__}")

    async with sessionmaker() as close_session, close_session.begin():
        row = await close_session.get(AgentRun, run_id, with_for_update=True)
        if row is not None:
            row.status = final_status
            row.provider = ctx.provider
            row.model = ctx.model
            row.tokens_in = tokens_in
            row.tokens_out = tokens_out
            row.finished_at = datetime.now(UTC)
            row.error = final_error

    await event_bus.publish(
        "agent.run",
        case_id=case_id,
        run_id=run_id,
        agent=spec.name.value,
        status=final_status.value,
    )
    return RunOutcome(
        run_id=run_id,
        status=final_status,
        actions_taken=ctx.guard_state.actions_taken,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        error=final_error,
    )
