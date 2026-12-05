"""Tests for agent runtime, guards, timeouts, locks, debounce and redaction."""

import asyncio
import json
import uuid
from datetime import UTC, datetime, timedelta

from pydantic import SecretStr
from sqlalchemy import select

from app.agents.intake.agent import build_intake_spec, process_intake
from app.agents.llm import ModelReply, ModelUnavailable, ScriptedModel, ToolCall, load_scripted_replies
from app.agents.runtime import run_agent
from app.core.config import get_settings
from app.db.session import get_sessionmaker
from app.models.agent import AgentRun, AgentRunStatus, AgentStep, AgentStepKind
from app.models.enums import Sex
from app.models.job import Job, JobStatus
from app.models.message import MessageChannel
from app.models.missing_report import CaseStatus, MissingReport
from app.services.event_bus import event_bus
from app.services.messaging import receive_inbound
from app.worker.runner import run_once


async def _create_sms_case(phone: str = "03001234567", text: str = "Mera beta Ali, 9 saal, Johi se, neeli shirt") -> uuid.UUID:
    async with get_sessionmaker()() as session:
        report = await receive_inbound(
            session, phone, text, f"gw-{uuid.uuid4()}", MessageChannel.TEST
        )
        assert report is not None
        return report.id


async def test_scripted_run_records_steps_updates_case_and_enqueues_match() -> None:
    case_id = await _create_sms_case()
    events: list[str] = []

    async with event_bus.subscribe() as queue:
        model = ScriptedModel(
            [
                ModelReply(
                    tool_calls=[
                        ToolCall(
                            "1",
                            "record_plan",
                            json.dumps({"steps": ["Extract fields", "Mark ready"]}),
                        )
                    ],
                    model="scripted-1",
                    provider="scripted",
                    tokens_in=20,
                    tokens_out=10,
                ),
                ModelReply(
                    tool_calls=[
                        ToolCall(
                            "2",
                            "update_report",
                            json.dumps(
                                {
                                    "name": "Ali",
                                    "age_years": 9,
                                    "sex": "male",
                                    "origin_village": "Johi",
                                    "clothing": "neeli shirt",
                                    "confidence": 0.92,
                                    "evidence": {"name": "Mera beta Ali"},
                                }
                            ),
                        )
                    ],
                    model="scripted-1",
                    provider="scripted",
                    tokens_in=30,
                    tokens_out=15,
                ),
                ModelReply(
                    tool_calls=[
                        ToolCall(
                            "3",
                            "mark_ready_for_search",
                            json.dumps({"summary": "9yo boy Ali from Johi in blue shirt"}),
                        )
                    ],
                    model="scripted-1",
                    provider="scripted",
                ),
                ModelReply(
                    tool_calls=[
                        ToolCall(
                            "4",
                            "finish",
                            json.dumps({"outcome": "ready_for_search", "note": "Complete"}),
                        )
                    ],
                    model="scripted-1",
                    provider="scripted",
                ),
            ]
        )
        outcome = await process_intake(case_id, trigger="test", model_client=model)
        while not queue.empty():
            events.append(queue.get_nowait().name)

    assert outcome.status == AgentRunStatus.SUCCEEDED
    assert outcome.tokens_in == 50
    assert outcome.tokens_out == 25
    assert "agent.run" in events
    assert "agent.step" in events

    async with get_sessionmaker()() as session:
        report = await session.get(MissingReport, case_id)
        assert report is not None
        assert report.status == CaseStatus.SEARCHING
        assert report.name == "Ali"
        assert "ali" in report.name_variants
        steps = (
            await session.execute(
                select(AgentStep).where(AgentStep.run_id == outcome.run_id).order_by(AgentStep.seq)
            )
        ).scalars().all()
        assert any(s.kind == AgentStepKind.PLAN for s in steps)
        assert any(s.kind == AgentStepKind.TOOL_RESULT and s.name == "update_report" for s in steps)
        match_job = await session.scalar(
            select(Job).where(Job.type == "match.run", Job.payload["case_id"].astext == str(case_id))
        )
        assert match_job is not None


async def test_guard_blocks_before_plan_unknown_tool_and_extra_fields() -> None:
    case_id = await _create_sms_case()
    model = ScriptedModel(
        [
            # 1. Tool before record_plan -> blocked
            ModelReply(
                tool_calls=[
                    ToolCall("1", "update_report", json.dumps({"name": "Ali", "confidence": 0.9}))
                ]
            ),
            # 2. Plan
            ModelReply(
                tool_calls=[ToolCall("2", "record_plan", json.dumps({"steps": ["Plan first"]}))]
            ),
            # 3. Unknown tool + extra field (case_id) -> both blocked
            ModelReply(
                tool_calls=[
                    ToolCall("3", "nonexistent_tool", "{}"),
                    ToolCall(
                        "4",
                        "update_report",
                        json.dumps({"name": "Ali", "confidence": 0.9, "case_id": str(case_id)}),
                    ),
                    ToolCall(
                        "5",
                        "ask_followup",
                        json.dumps({"question_key": "age", "text": "Umar?", "phone": "03001112222"}),
                    ),
                ]
            ),
            # 4. Valid update + ready + finish
            ModelReply(
                tool_calls=[
                    ToolCall(
                        "6",
                        "update_report",
                        json.dumps(
                            {
                                "name": "Ali",
                                "sex": "male",
                                "origin_village": "Johi",
                                "clothing": "neeli shirt",
                                "confidence": 0.9,
                            }
                        ),
                    ),
                    ToolCall("7", "mark_ready_for_search", json.dumps({"summary": "Done"})),
                    ToolCall("8", "finish", json.dumps({"outcome": "ready_for_search", "note": "Ok"})),
                ]
            ),
        ]
    )
    outcome = await process_intake(case_id, trigger="test", model_client=model)
    assert outcome.status == AgentRunStatus.SUCCEEDED

    async with get_sessionmaker()() as session:
        guards = (
            await session.execute(
                select(AgentStep)
                .where(AgentStep.run_id == outcome.run_id, AgentStep.kind == AgentStepKind.GUARD)
                .order_by(AgentStep.seq)
            )
        ).scalars().all()
        assert len(guards) == 4
        assert "plan_required" in guards[0].payload["reason"]
        assert "unknown_tool" in guards[1].payload["reason"]
        assert "Extra inputs are not permitted" in guards[2].payload["reason"]
        assert "Extra inputs are not permitted" in guards[3].payload["reason"]


async def test_step_limit_escalates_case() -> None:
    case_id = await _create_sms_case()
    settings = get_settings().model_copy(update={"agent_max_steps": 2})
    model = ScriptedModel(
        [
            ModelReply(tool_calls=[ToolCall("1", "record_plan", json.dumps({"steps": ["Step 1"]}))]),
            ModelReply(
                tool_calls=[ToolCall("2", "update_report", json.dumps({"name": "Ali", "confidence": 0.8}))]
            ),
        ]
    )
    outcome = await process_intake(case_id, trigger="test", model_client=model, settings=settings)
    assert outcome.status == AgentRunStatus.ESCALATED
    async with get_sessionmaker()() as session:
        report = await session.get(MissingReport, case_id)
        assert report is not None
        assert report.status == CaseStatus.ESCALATED


async def test_wall_clock_timeout_escalates_case() -> None:
    case_id = await _create_sms_case()
    settings = get_settings().model_copy(update={"agent_run_timeout_seconds": 0.05})

    class _SlowModel:
        async def complete(self, *_args: object, **_kwargs: object) -> ModelReply:
            await asyncio.sleep(0.2)
            return ModelReply(text="late")

    outcome = await process_intake(
        case_id, trigger="test", model_client=_SlowModel(), settings=settings
    )
    assert outcome.status == AgentRunStatus.ESCALATED
    assert outcome.error == "run_timeout_exceeded"


async def test_model_unavailable_triggers_fallback_and_marks_run_fallback() -> None:
    case_id = await _create_sms_case(text="Mera beta Ali, 9 saal, Johi se, neeli shirt")

    class _DownModel:
        async def complete(self, *_args: object, **_kwargs: object) -> ModelReply:
            raise ModelUnavailable("both down")

    outcome = await process_intake(case_id, trigger="test", model_client=_DownModel())
    assert outcome.status == AgentRunStatus.FALLBACK
    async with get_sessionmaker()() as session:
        report = await session.get(MissingReport, case_id)
        assert report is not None
        assert report.status == CaseStatus.SEARCHING
        assert report.name == "Ali"
        assert report.age_years == 9
        assert report.sex == Sex.MALE
        steps = (
            await session.execute(
                select(AgentStep).where(
                    AgentStep.run_id == outcome.run_id, AgentStep.kind == AgentStepKind.FALLBACK
                )
            )
        ).scalars().all()
        assert len(steps) >= 2


async def test_burst_sms_debounce_and_advisory_lock() -> None:
    # 3 SMS in a burst -> only the newest intake.process job runs.
    async with get_sessionmaker()() as session:
        r1 = await receive_inbound(session, "03005556666", "Mera beta", "b1", MessageChannel.TEST)
        assert r1 is not None
        case_id = r1.id
        await receive_inbound(session, "03005556666", "Ali 9 saal", "b2", MessageChannel.TEST)
        await receive_inbound(
            session, "03005556666", "Johi se neeli shirt", "b3", MessageChannel.TEST
        )

    # Make all queued jobs due now.
    async with get_sessionmaker()() as session, session.begin():
        jobs_list = (
            await session.execute(select(Job).where(Job.type == "intake.process"))
        ).scalars().all()
        assert len(jobs_list) == 3
        past = datetime.now(UTC) - timedelta(seconds=1)
        for j in jobs_list:
            j.run_after = past

    load_scripted_replies(
        [
            ModelReply(tool_calls=[ToolCall("1", "record_plan", json.dumps({"steps": ["Extract"]}))]),
            ModelReply(
                tool_calls=[
                    ToolCall(
                        "2",
                        "update_report",
                        json.dumps(
                            {
                                "name": "Ali",
                                "age_years": 9,
                                "sex": "male",
                                "origin_village": "Johi",
                                "clothing": "neeli shirt",
                                "confidence": 0.9,
                            }
                        ),
                    ),
                    ToolCall("3", "mark_ready_for_search", json.dumps({"summary": "Ready"})),
                    ToolCall("4", "finish", json.dumps({"outcome": "ready_for_search", "note": "Ok"})),
                ]
            ),
        ]
    )

    # Drain queue.
    for _ in range(10):
        if not await run_once():
            break

    async with get_sessionmaker()() as session:
        runs = (
            await session.execute(select(AgentRun).where(AgentRun.missing_report_id == case_id))
        ).scalars().all()
        assert len(runs) == 1


async def test_no_secret_or_phone_in_step_payloads() -> None:
    case_id = await _create_sms_case(phone="03009998888", text="Call 03009998888 for Ali")
    settings = get_settings().model_copy(
        update={"llm_api_key": SecretStr("super-secret-api-key-12345")}
    )
    model = ScriptedModel(
        [
            ModelReply(
                text="key super-secret-api-key-12345 phone 03009998888",
                tool_calls=[
                    ToolCall(
                        "1",
                        "record_plan",
                        json.dumps({"steps": ["Check 03009998888 and super-secret-api-key-12345"]}),
                    )
                ],
            ),
            ModelReply(
                tool_calls=[
                    ToolCall("2", "escalate", json.dumps({"reason": "Test redaction 03009998888"}))
                ]
            ),
        ]
    )
    outcome = await run_agent(
        build_intake_spec(settings),
        case_id=case_id,
        trigger="test",
        initial_messages=[{"role": "user", "content": "hi"}],
        sessionmaker=get_sessionmaker(),
        model_client=model,
        settings=settings,
    )
    async with get_sessionmaker()() as session:
        steps = (
            await session.execute(select(AgentStep).where(AgentStep.run_id == outcome.run_id))
        ).scalars().all()
        serialized = json.dumps([s.payload for s in steps])
        assert "03009998888" not in serialized
        assert "super-secret-api-key-12345" not in serialized
