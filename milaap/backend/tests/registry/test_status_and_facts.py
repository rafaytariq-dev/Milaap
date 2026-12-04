"""Status transitions and private facts."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest

from app.core.config import get_settings
from app.models.enums import Role
from tests.factories import auth_headers, make_camp, make_user
from tests.registry.helpers import FOUND, register, secret_answer


@pytest.mark.parametrize("target", ["reunited", "transferred"])
async def test_allowed_transitions_set_expiry(client: httpx.AsyncClient, target: str) -> None:
    camp = await make_camp()
    coordinator = await make_user(Role.COORDINATOR)
    record = await register(client, coordinator, camp_id=str(camp.id))

    response = await client.post(
        f"{FOUND}/{record['id']}/status",
        json={"status": target, "note": "  Handed to her uncle with ID checked.  "},
        headers=auth_headers(coordinator),
    )

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["status"] == target
    expires = datetime.fromisoformat(data["expires_at"])
    expected = datetime.now(UTC) + timedelta(days=get_settings().record_retention_days)
    assert abs(expires - expected) < timedelta(minutes=5)


async def test_other_transitions_are_409(client: httpx.AsyncClient) -> None:
    camp = await make_camp()
    admin = await make_user(Role.ADMIN)
    record = await register(client, admin, camp_id=str(camp.id))
    path = f"{FOUND}/{record['id']}/status"
    headers = auth_headers(admin)

    same = await client.post(path, json={"status": "in_care", "note": "n"}, headers=headers)
    assert same.status_code == 409
    assert same.json()["error"]["code"] == "invalid_status_transition"

    await client.post(path, json={"status": "reunited", "note": "Found family"}, headers=headers)
    for target in ("in_care", "transferred", "reunited"):
        again = await client.post(path, json={"status": target, "note": "n"}, headers=headers)
        assert again.status_code == 409, target


@pytest.mark.parametrize("body", [{"status": "reunited"}, {"status": "reunited", "note": "  "}])
async def test_note_is_required(client: httpx.AsyncClient, body: dict[str, str]) -> None:
    camp = await make_camp()
    admin = await make_user(Role.ADMIN)
    record = await register(client, admin, camp_id=str(camp.id))
    response = await client.post(
        f"{FOUND}/{record['id']}/status", json=body, headers=auth_headers(admin)
    )
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "note"


async def test_add_list_and_delete_facts(client: httpx.AsyncClient) -> None:
    camp = await make_camp()
    volunteer = await make_user(Role.VOLUNTEER, camp)
    coordinator = await make_user(Role.COORDINATOR)
    record = await register(client, volunteer, approx_age=8)
    path = f"{FOUND}/{record['id']}/facts"

    added = await client.post(
        path,
        json={"topic": " Father's name ", "answer": secret_answer()},
        headers=auth_headers(volunteer),
    )
    assert added.status_code == 201
    fact = added.json()["data"]
    assert set(fact) == {"id", "topic", "created_at"}
    assert fact["topic"] == "Father's name"

    detail = await client.get(f"{FOUND}/{record['id']}", headers=auth_headers(volunteer))
    assert [f["topic"] for f in detail.json()["data"]["facts"]] == [
        "Mother's name",
        "Father's name",
    ]

    forbidden = await client.delete(f"{path}/{fact['id']}", headers=auth_headers(volunteer))
    assert forbidden.status_code == 403

    deleted = await client.delete(f"{path}/{fact['id']}", headers=auth_headers(coordinator))
    assert deleted.status_code == 200
    assert deleted.json()["data"] == {"id": fact["id"]}

    missing = await client.delete(f"{path}/{fact['id']}", headers=auth_headers(coordinator))
    assert missing.status_code == 404

    # The child's last fact cannot be removed.
    remaining = await client.get(f"{FOUND}/{record['id']}", headers=auth_headers(coordinator))
    last_id = remaining.json()["data"]["facts"][0]["id"]
    last = await client.delete(f"{path}/{last_id}", headers=auth_headers(coordinator))
    assert last.status_code == 409
    assert last.json()["error"]["code"] == "facts_required_for_minor"


async def test_adult_can_lose_every_fact(client: httpx.AsyncClient) -> None:
    camp = await make_camp()
    admin = await make_user(Role.ADMIN)
    record = await register(client, admin, camp_id=str(camp.id), approx_age=50)
    fact_id = record["facts"][0]["id"]
    response = await client.delete(
        f"{FOUND}/{record['id']}/facts/{fact_id}", headers=auth_headers(admin)
    )
    assert response.status_code == 200


async def test_fact_answer_length_limits(client: httpx.AsyncClient) -> None:
    camp = await make_camp()
    volunteer = await make_user(Role.VOLUNTEER, camp)
    record = await register(client, volunteer)
    path = f"{FOUND}/{record['id']}/facts"
    too_long = await client.post(
        path, json={"topic": "T", "answer": "a" * 81}, headers=auth_headers(volunteer)
    )
    assert too_long.status_code == 422
    within_limit = await client.post(
        path,
        json={"topic": "T", "answer": secret_answer("x" * 60)},
        headers=auth_headers(volunteer),
    )
    assert within_limit.status_code == 201
