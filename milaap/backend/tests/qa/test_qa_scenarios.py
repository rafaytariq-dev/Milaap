"""Iteration 8 QA scenario and edge-case tests."""

import uuid
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import select

from app.core.security import encrypt_text, keyed_hash
from app.db.session import get_sessionmaker
from app.models.agent import MatchCandidate, MatchStatus
from app.models.enums import Role, Sex
from app.models.found_person import FoundPerson
from app.models.job import Job
from app.models.message import (
    Message,
    MessageChannel,
    MessageDirection,
    MessagePurpose,
    MessageStatus,
)
from app.models.missing_report import CaseStatus
from app.models.private_fact import PrivateFact
from app.models.verification import Verification, VerificationResult
from app.services import names
from app.services.messaging import receive_inbound
from app.services.verification import grade_claim
from tests.factories import auth_headers, make_camp, make_user


def test_multi_guess_claim_rejected() -> None:
    fact = PrivateFact(
        id=uuid.uuid4(),
        found_person_id=uuid.uuid4(),
        topic="Sister",
        answer_enc=encrypt_text("Sana"),
        answer_key=keyed_hash(names.normalize("Sana")),
        created_by=uuid.uuid4(),
    )
    assert grade_claim("Sana", fact) == VerificationResult.MATCH
    assert grade_claim("Sana or Sara or Saima", fact) == VerificationResult.NO_MATCH
    assert grade_claim("Sana, Sara", fact) == VerificationResult.NO_MATCH
    assert grade_claim("Sana ya Sara", fact) == VerificationResult.NO_MATCH
    assert grade_claim("Sana/Sara", fact) == VerificationResult.NO_MATCH


async def test_two_families_matching_same_found_person_blocked(client: httpx.AsyncClient) -> None:
    camp = await make_camp("Dadu Camp", district="Dadu")
    coord = await make_user(Role.COORDINATOR, camp=camp)
    vol = await make_user(Role.VOLUNTEER, camp=camp)

    async with get_sessionmaker()() as session:
        person = FoundPerson(
            camp_id=camp.id,
            registered_by=vol.id,
            name="Ali",
            name_variants=names.name_variants("Ali"),
            approx_age=9,
            age_is_estimate=True,
            sex=Sex.MALE,
            is_minor=True,
        )
        session.add(person)
        await session.flush()
        pf = PrivateFact(
            found_person_id=person.id,
            topic="Sister",
            answer_enc=encrypt_text("Sana"),
            answer_key=keyed_hash("sana"),
            created_by=vol.id,
        )
        session.add(pf)
        await session.commit()

    cand_ids: list[uuid.UUID] = []
    for idx, phone in enumerate(("03001112233", "03001112244")):
        async with get_sessionmaker()() as session:
            rep = await receive_inbound(
                session, phone, "Ali 9", f"two-fam-{idx}-{uuid.uuid4()}", MessageChannel.TEST
            )
            assert rep is not None
            rep.status = CaseStatus.AWAITING_APPROVAL
            cand = MatchCandidate(
                missing_report_id=rep.id,
                found_person_id=person.id,
                score=0.9,
                factors={},
                status=MatchStatus.VERIFIED,
            )
            session.add(cand)
            await session.flush()
            msg = Message(
                direction=MessageDirection.OUT,
                contact_id=rep.contact_id,
                missing_report_id=rep.id,
                body="Behan?",
                purpose=MessagePurpose.VERIFICATION,
                status=MessageStatus.SENT,
                channel=MessageChannel.TEST,
            )
            session.add(msg)
            await session.flush()
            session.add(
                Verification(
                    match_candidate_id=cand.id,
                    private_fact_id=pf.id,
                    question_text="Behan?",
                    question_message_id=msg.id,
                    claimed_value="Sana",
                    result=VerificationResult.MATCH,
                    expires_at=datetime.now(UTC) + timedelta(hours=24),
                )
            )
            await session.commit()
            cand_ids.append(cand.id)

    meet_at = (datetime.now(UTC) + timedelta(hours=3)).isoformat()
    r1 = await client.post(
        f"/api/v1/matches/{cand_ids[0]}/decision",
        json={"decision": "approved", "meet_at": meet_at},
        headers=auth_headers(coord),
    )
    assert r1.status_code == 200

    r2 = await client.post(
        f"/api/v1/matches/{cand_ids[1]}/decision",
        json={"decision": "approved", "meet_at": meet_at},
        headers=auth_headers(coord),
    )
    assert r2.status_code == 409
    assert r2.json()["error"]["code"] == "person_already_reunifying"


async def test_deactivated_volunteer_refused(client: httpx.AsyncClient) -> None:
    camp = await make_camp("Deact Camp", district="Dadu")
    vol = await make_user(Role.VOLUNTEER, camp=camp, is_active=False)
    res = await client.get("/api/v1/auth/me", headers=auth_headers(vol))
    assert res.status_code == 401


async def test_sms_input_edge_cases() -> None:
    phone = "03007778899"
    for idx, text in enumerate(
        [
            "9",
            "😊",
            "میرا بیٹا علی لاپتہ ہے",
            "x" * 1000,
        ]
    ):
        async with get_sessionmaker()() as session:
            rep = await receive_inbound(
                session, phone, text, f"edge-{idx}-{uuid.uuid4()}", MessageChannel.TEST
            )
            assert rep is not None
            await session.commit()

    async with get_sessionmaker()() as session:
        jobs = list(
            (await session.execute(select(Job).where(Job.type == "intake.process")))
            .scalars()
            .all()
        )
        assert len(jobs) >= 1
