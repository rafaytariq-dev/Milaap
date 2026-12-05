"""Iteration 6 integration, hardening, routing matrix, job inventory and privacy tests."""

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from app.agents.llm import CircuitBreaker, LlmCallError, ModelReply, ResilientModel, ScriptedModel
from app.core.config import Settings
from app.core.rate_limit import limiter
from app.core.security import encrypt_text, keyed_hash
from app.db.session import get_sessionmaker
from app.models.agent import AgentRun, AgentRunStatus, AgentStep, AgentStepKind, MatchCandidate, MatchStatus
from app.models.enums import Role, Sex
from app.models.found_person import FoundPerson
from app.models.job import Job, JobStatus
from app.models.message import Message, MessageChannel, MessageDirection, MessagePurpose, MessageStatus
from app.models.missing_report import CaseSource, CaseStatus, MissingReport
from app.models.private_fact import PrivateFact
from app.models.verification import Verification, VerificationResult
from app.services.invariants import assert_invariants
from app.services.messaging import receive_inbound
from app.services.privacy import purge_expired_data
from app.worker.registry import handlers
from app.worker.runner import _register_handlers
from tests.factories import auth_headers, make_camp, make_user


@pytest.mark.parametrize(
    ("status", "expected_job", "creates_new_case"),
    [
        (CaseStatus.RECEIVED, "intake.process", False),
        (CaseStatus.NEEDS_INFO, "intake.process", False),
        (CaseStatus.SEARCHING, None, False),
        (CaseStatus.NO_MATCH_WATCHING, None, False),
        (CaseStatus.CANDIDATE_FOUND, None, False),
        (CaseStatus.VERIFYING, "verify.process_reply", False),
        (CaseStatus.AWAITING_APPROVAL, None, False),
        (CaseStatus.REUNIFICATION_SENT, None, False),
        (CaseStatus.ESCALATED, None, False),
        (CaseStatus.REUNITED, "intake.process", True),
        (CaseStatus.CLOSED, "intake.process", True),
    ],
)
async def test_inbound_sms_routing_matrix(
    status: CaseStatus, expected_job: str | None, creates_new_case: bool
) -> None:
    phone = f"0302{abs(hash(status.value)) % 10_000_000:07d}"
    async with get_sessionmaker()() as session:
        first = await receive_inbound(
            session, phone, "First message", f"rm-1-{status.value}-{uuid.uuid4()}", MessageChannel.TEST
        )
        assert first is not None
        first_id = first.id
        first.status = status
        await session.commit()

    async with get_sessionmaker()() as session:
        # Clear initial jobs
        old_jobs = list((await session.execute(select(Job))).scalars().all())
        for j in old_jobs:
            await session.delete(j)
        await session.commit()

    async with get_sessionmaker()() as session:
        second = await receive_inbound(
            session, phone, "Follow-up message", f"rm-2-{status.value}-{uuid.uuid4()}", MessageChannel.TEST
        )
        assert second is not None
        if creates_new_case:
            assert second.id != first_id
        else:
            assert second.id == first_id

        jobs = list((await session.execute(select(Job))).scalars().all())
        job_types = {j.type for j in jobs}
        if expected_job:
            assert expected_job in job_types
        else:
            assert "intake.process" not in job_types
            assert "verify.process_reply" not in job_types


def test_job_inventory_complete() -> None:
    _register_handlers()
    expected = {
        "case.acknowledge",
        "sms.send",
        "intake.process",
        "match.run",
        "match.rerun_for_found",
        "verify.start",
        "verify.process_reply",
        "verify.expire",
        "reunification.check",
        "privacy.purge",
    }
    assert expected.issubset(set(handlers.keys()))


async def test_privacy_purge_idempotent() -> None:
    camp = await make_camp("Purge Camp", district="Dadu")
    vol = await make_user(Role.VOLUNTEER, camp=camp)
    past = datetime.now(UTC) - timedelta(days=1)

    async with get_sessionmaker()() as session:
        report = await receive_inbound(
            session, "03005556666", "Secret child Ali", f"purge-{uuid.uuid4()}", MessageChannel.TEST
        )
        assert report is not None
        report.name = "Ali"
        report.name_variants = ["ali"]
        report.origin_village = "Johi"
        report.status = CaseStatus.CLOSED
        report.expires_at = past

        person = FoundPerson(
            camp_id=camp.id,
            registered_by=vol.id,
            name="Ali",
            name_variants=["ali"],
            sex=Sex.MALE,
            stated_village="Johi",
            is_minor=True,
            expires_at=past,
        )
        session.add(person)
        await session.flush()
        session.add(
            PrivateFact(
                found_person_id=person.id,
                topic="Sister",
                answer_enc=encrypt_text("Sana"),
                answer_key=keyed_hash("sana"),
                created_by=vol.id,
            )
        )
        run = AgentRun(
            agent="intake",
            missing_report_id=report.id,
            trigger="test",
            status=AgentRunStatus.SUCCEEDED,
        )
        session.add(run)
        await session.flush()
        session.add(
            AgentStep(
                run_id=run.id,
                seq=1,
                kind=AgentStepKind.TOOL_CALL,
                name="update_report",
                payload={"name": "Ali"},
            )
        )
        await session.commit()

    async with get_sessionmaker()() as session:
        c1 = await purge_expired_data(session)
        await session.commit()
        assert c1["reports_purged"] == 1
        assert c1["found_persons_purged"] == 1
        assert c1["facts_deleted"] == 1

    async with get_sessionmaker()() as session:
        c2 = await purge_expired_data(session)
        await session.commit()
        assert c2["reports_purged"] == 0
        assert c2["found_persons_purged"] == 0
        await assert_invariants(session)


async def test_security_headers_and_rate_limit(client: httpx.AsyncClient) -> None:
    res = await client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["referrer-policy"] == "no-referrer"
    assert res.headers["x-frame-options"] == "DENY"

    limiter.reset()
    for _ in range(5):
        await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@milaap.test", "password": "wrong-password-123"},
        )
    limited = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@milaap.test", "password": "wrong-password-123"},
    )
    assert limited.status_code == 429
    assert "retry-after" in limited.headers
    limiter.reset()


def test_production_settings_guards() -> None:
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        Settings(
            app_env="production",
            database_url="postgresql+asyncpg://u:p@localhost/db",
            cors_origins=["*"],
            jwt_secret="a" * 40,
            data_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            phone_hash_key="b" * 40,
            sms_webhook_secret="c" * 40,
        )


async def test_circuit_breaker_opens_after_429s() -> None:
    cb = CircuitBreaker(threshold_429=2, open_seconds=300.0)
    assert not cb.is_open()
    cb.record_429()
    assert not cb.is_open()
    cb.record_429()
    assert cb.is_open()

    async def _no_sleep(_d: float) -> None:
        return None

    primary = ScriptedModel([LlmCallError("429", status_code=429, retryable=True)] * 3)
    fallback = ScriptedModel([ModelReply(text="ok", provider="ollama", model="qwen2.5:3b")])
    rm = ResilientModel(primary, fallback, max_retries=1, sleep_fn=_no_sleep)
    reply = await rm.complete([], [])
    assert reply.provider == "ollama"


async def test_admin_system_and_purge_endpoints(client: httpx.AsyncClient) -> None:
    admin = await make_user(Role.ADMIN)
    res = await client.get("/api/v1/admin/system", headers=auth_headers(admin))
    assert res.status_code == 200
    assert "jobs_by_status" in res.json()["data"]
    inv = await client.get("/api/v1/admin/invariants", headers=auth_headers(admin))
    assert inv.status_code == 200
    assert inv.json()["data"]["ok"] is True
