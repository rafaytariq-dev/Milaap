"""Audit rows for every mutating action; answers encrypted at rest and never echoed."""

import httpx
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decrypt_text, keyed_hash
from app.models.audit import AuditLog
from app.models.enums import ActorType, Role
from app.models.private_fact import PrivateFact
from app.services.names import normalize
from tests.factories import auth_headers, make_camp, make_user
from tests.registry.helpers import FOUND, register, secret_answer


async def test_every_mutation_is_audited(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    admin = await make_user(Role.ADMIN)
    headers = auth_headers(admin)
    answer = secret_answer("audit")

    camp = (
        await client.post("/api/v1/camps", json={"name": "A", "district": "D"}, headers=headers)
    ).json()["data"]
    await client.patch(f"/api/v1/camps/{camp['id']}", json={"district": "E"}, headers=headers)
    user = (
        await client.post(
            "/api/v1/users",
            json={
                "email": "u@milaap.test",
                "full_name": "U",
                "role": "coordinator",
                "password": "long-enough-password",
            },
            headers=headers,
        )
    ).json()["data"]
    await client.patch(f"/api/v1/users/{user['id']}", json={"full_name": "U2"}, headers=headers)
    await client.post(
        f"/api/v1/users/{user['id']}/reset-password",
        json={"password": "another-long-password"},
        headers=headers,
    )
    person = await register(
        client, admin, camp_id=camp["id"], facts=[{"topic": "Mother's name", "answer": answer}]
    )
    await client.patch(f"{FOUND}/{person['id']}", json={"marks": "Mole"}, headers=headers)
    fact = (
        await client.post(
            f"{FOUND}/{person['id']}/facts",
            json={"topic": "Father's name", "answer": secret_answer()},
            headers=headers,
        )
    ).json()["data"]
    await client.delete(f"{FOUND}/{person['id']}/facts/{fact['id']}", headers=headers)
    await client.post(
        f"{FOUND}/{person['id']}/status",
        json={"status": "transferred", "note": "Moved to Sukkur"},
        headers=headers,
    )

    rows = (await db_session.scalars(select(AuditLog).order_by(AuditLog.created_at))).all()
    actions = [row.action for row in rows if row.actor_id == admin.id]
    assert actions == [
        "camp_created",
        "camp_updated",
        "user_created",
        "user_updated",
        "user_password_reset",
        "found_person_created",
        "found_person_updated",
        "private_fact_added",
        "private_fact_deleted",
        "found_person_status_changed",
    ]
    by_action = {row.action: row for row in rows}
    assert by_action["found_person_created"].details == {
        "ref_no": "FP-0001",
        "camp_id": camp["id"],
        "facts": 1,
    }
    assert by_action["found_person_created"].entity == "found_person"
    assert by_action["found_person_created"].entity_id == person["id"]
    assert by_action["found_person_updated"].details == {"fields": ["marks"]}
    assert by_action["found_person_status_changed"].details == {
        "from": "in_care",
        "to": "transferred",
        "note": "Moved to Sukkur",
    }
    assert by_action["private_fact_added"].details["topic"] == "Father's name"
    assert all(row.actor_type is ActorType.USER for row in rows)
    for row in rows:
        assert answer not in str(row.details)
        assert "long-enough-password" not in str(row.details)
        assert "another-long-password" not in str(row.details)


async def test_answers_are_encrypted_at_rest(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    camp = await make_camp()
    volunteer = await make_user(Role.VOLUNTEER, camp)
    answer = secret_answer("Sana")
    person = await register(
        client, volunteer, facts=[{"topic": "Younger sister's name", "answer": f"  {answer} "}]
    )

    raw = (
        await db_session.execute(
            text("SELECT answer_enc, answer_key FROM private_facts WHERE found_person_id = :id"),
            {"id": person["id"]},
        )
    ).one()
    assert answer not in raw.answer_enc
    assert answer.lower() not in raw.answer_enc.lower()
    assert decrypt_text(raw.answer_enc) == answer
    assert raw.answer_key == keyed_hash(normalize(answer))
    assert answer not in raw.answer_key

    fact = await db_session.scalar(select(PrivateFact))
    assert fact is not None
    assert answer not in repr(fact)
    assert fact.answer_enc not in repr(fact)
