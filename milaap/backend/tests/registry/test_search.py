"""Search across spellings and scripts, filters and pagination."""

from typing import Any

import httpx
import pytest

from app.models.camp import Camp
from app.models.enums import Role
from app.models.user import User
from tests.factories import auth_headers, make_camp, make_user
from tests.registry.helpers import FOUND, register


async def _search(client: httpx.AsyncClient, user: User, **params: Any) -> dict[str, Any]:
    response = await client.get(FOUND, params=params, headers=auth_headers(user))
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


@pytest.fixture
async def setup() -> tuple[Camp, Camp, User]:
    return await make_camp("Dadu"), await make_camp("Johi"), await make_user(Role.COORDINATOR)


@pytest.mark.parametrize("query", ["Mohammad", "Mohd Ali", "محمد", "muhammad ali", "Muhamad"])
async def test_name_found_by_other_spellings(
    client: httpx.AsyncClient, setup: tuple[Camp, Camp, User], query: str
) -> None:
    dadu, _johi, coordinator = setup
    target = await register(client, coordinator, camp_id=str(dadu.id), name="Muhammad Ali")
    await register(client, coordinator, camp_id=str(dadu.id), name="Zainab Bibi")

    body = await _search(client, coordinator, q=query)

    assert [row["id"] for row in body["data"]] == [target["id"]]
    assert body["meta"]["total"] == 1


async def test_every_word_of_the_query_must_match(
    client: httpx.AsyncClient, setup: tuple[Camp, Camp, User]
) -> None:
    dadu, _johi, coordinator = setup
    await register(client, coordinator, camp_id=str(dadu.id), name="Muhammad Ali")
    await register(client, coordinator, camp_id=str(dadu.id), name="Muhammad Usman")

    assert (await _search(client, coordinator, q="Mohd Usman"))["meta"]["total"] == 1
    assert (await _search(client, coordinator, q="Mohd"))["meta"]["total"] == 2


async def test_urdu_record_found_by_roman_query(
    client: httpx.AsyncClient, setup: tuple[Camp, Camp, User]
) -> None:
    dadu, _johi, coordinator = setup
    target = await register(client, coordinator, camp_id=str(dadu.id), name="عائشہ")
    body = await _search(client, coordinator, q="Ayesha")
    assert [row["id"] for row in body["data"]] == [target["id"]]


async def test_ref_no_exact_match(
    client: httpx.AsyncClient, setup: tuple[Camp, Camp, User]
) -> None:
    dadu, _johi, coordinator = setup
    first = await register(client, coordinator, camp_id=str(dadu.id), name="Ali")
    second = await register(client, coordinator, camp_id=str(dadu.id), name="Sana")

    assert [r["id"] for r in (await _search(client, coordinator, q="FP-0002"))["data"]] == [
        second["id"]
    ]
    assert [r["id"] for r in (await _search(client, coordinator, q="fp-0001"))["data"]] == [
        first["id"]
    ]
    assert (await _search(client, coordinator, q="FP-0003"))["meta"]["total"] == 0


async def test_filters_and_pagination(
    client: httpx.AsyncClient, setup: tuple[Camp, Camp, User]
) -> None:
    dadu, johi, coordinator = setup
    ids = []
    for age in (5, 9, 15, 30, 45):
        record = await register(
            client, coordinator, camp_id=str(dadu.id), name="Ali", approx_age=age
        )
        ids.append(record["id"])
    johi_record = await register(client, coordinator, camp_id=str(johi.id), approx_age=8)
    await client.post(
        f"{FOUND}/{ids[0]}/status",
        json={"status": "reunited", "note": "Mother came"},
        headers=auth_headers(coordinator),
    )

    everyone = await _search(client, coordinator)
    assert everyone["meta"] == {"page": 1, "page_size": 20, "total": 6}
    # Newest first.
    assert [row["id"] for row in everyone["data"]] == [johi_record["id"], *reversed(ids)]

    assert (await _search(client, coordinator, camp_id=str(johi.id)))["meta"]["total"] == 1
    assert (await _search(client, coordinator, is_minor="true"))["meta"]["total"] == 4
    assert (await _search(client, coordinator, is_minor="false"))["meta"]["total"] == 2
    assert (await _search(client, coordinator, status="reunited"))["meta"]["total"] == 1
    assert (await _search(client, coordinator, status="in_care"))["meta"]["total"] == 5
    assert (await _search(client, coordinator, min_age=9, max_age=30))["meta"]["total"] == 3
    assert (await _search(client, coordinator, camp_id=str(dadu.id), is_minor="true", q="Aly"))[
        "meta"
    ]["total"] == 3

    page_two = await _search(client, coordinator, page=2, page_size=4)
    assert page_two["meta"] == {"page": 2, "page_size": 4, "total": 6}
    assert len(page_two["data"]) == 2
    beyond = await _search(client, coordinator, page=5, page_size=4)
    assert beyond["data"] == []
    assert beyond["meta"]["total"] == 6


async def test_volunteer_only_sees_their_camp(
    client: httpx.AsyncClient, setup: tuple[Camp, Camp, User]
) -> None:
    dadu, johi, coordinator = setup
    await register(client, coordinator, camp_id=str(dadu.id))
    await register(client, coordinator, camp_id=str(johi.id))
    volunteer = await make_user(Role.VOLUNTEER, johi)

    body = await _search(client, volunteer, camp_id=str(dadu.id))

    assert body["meta"]["total"] == 1
    assert body["data"][0]["camp_name"] == "Johi"


async def test_summary_fields(client: httpx.AsyncClient, setup: tuple[Camp, Camp, User]) -> None:
    dadu, _johi, coordinator = setup
    await register(client, coordinator, camp_id=str(dadu.id))
    row = (await _search(client, coordinator))["data"][0]
    assert set(row) == {
        "id",
        "ref_no",
        "name",
        "approx_age",
        "age_is_estimate",
        "sex",
        "is_minor",
        "status",
        "camp_id",
        "camp_name",
        "created_at",
    }


@pytest.mark.parametrize(
    "params",
    [{"page": 0}, {"page_size": 101}, {"min_age": -1}, {"status": "lost"}, {"q": "x" * 121}],
)
async def test_invalid_query_parameters(
    client: httpx.AsyncClient, setup: tuple[Camp, Camp, User], params: dict[str, Any]
) -> None:
    _dadu, _johi, coordinator = setup
    response = await client.get(FOUND, params=params, headers=auth_headers(coordinator))
    assert response.status_code == 422
