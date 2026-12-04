"""Registering, viewing and editing found persons, with role and camp rules."""

import httpx
import pytest

from app.models.enums import Role
from tests.factories import auth_headers, make_camp, make_user
from tests.registry.helpers import FOUND, register, secret_answer


async def test_admin_registers_an_adult(client: httpx.AsyncClient) -> None:
    camp = await make_camp("Dadu relief camp")
    admin = await make_user(Role.ADMIN, full_name="Ayesha Admin")

    data = await register(client, admin, camp_id=str(camp.id), name="  Muhammad Ali ")

    assert data["ref_no"] == "FP-0001"
    assert data["name"] == "Muhammad Ali"
    assert data["approx_age"] == 34
    assert data["is_minor"] is False
    assert data["status"] == "in_care"
    assert data["age_is_estimate"] is True
    assert data["camp_name"] == "Dadu relief camp"
    assert data["registered_by_name"] == "Ayesha Admin"
    assert data["expires_at"] is None
    assert [fact["topic"] for fact in data["facts"]] == ["Mother's name"]
    assert set(data["facts"][0]) == {"id", "topic", "created_at"}
    assert "name_variants" not in data


async def test_volunteer_registers_a_child_in_their_own_camp(client: httpx.AsyncClient) -> None:
    own = await make_camp("Johi relief camp")
    other = await make_camp("Mehar relief camp")
    volunteer = await make_user(Role.VOLUNTEER, own)

    data = await register(
        client,
        volunteer,
        camp_id=str(other.id),  # ignored: a volunteer always registers in their own camp
        name="Ali",
        approx_age=9,
        clothing="Blue shirt",
        marks="Scar on left hand",
        facts=[{"topic": "Younger sister's name", "answer": secret_answer("sister")}],
    )

    assert data["camp_id"] == str(own.id)
    assert data["is_minor"] is True


async def test_child_without_facts_is_refused(client: httpx.AsyncClient) -> None:
    camp = await make_camp()
    volunteer = await make_user(Role.VOLUNTEER, camp)

    response = await client.post(
        FOUND,
        json={"name": "Sana", "approx_age": 5, "sex": "female", "facts": []},
        headers=auth_headers(volunteer),
    )

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "facts_required_for_minor"
    assert error["details"] == [
        {"field": "facts", "message": "A child must have at least one private fact."}
    ]


async def test_unknown_age_marked_minor_needs_facts(client: httpx.AsyncClient) -> None:
    camp = await make_camp()
    volunteer = await make_user(Role.VOLUNTEER, camp)
    response = await client.post(
        FOUND,
        json={"approx_age": None, "is_minor": True, "sex": "unknown"},
        headers=auth_headers(volunteer),
    )
    assert response.json()["error"]["code"] == "facts_required_for_minor"

    data = await register(
        client, volunteer, name=None, approx_age=None, is_minor=True, sex="unknown"
    )
    assert data["is_minor"] is True
    assert data["name"] is None


async def test_age_decides_minor_status_over_the_flag(client: httpx.AsyncClient) -> None:
    camp = await make_camp()
    volunteer = await make_user(Role.VOLUNTEER, camp)
    adult = await register(client, volunteer, approx_age=40, is_minor=True)
    assert adult["is_minor"] is False


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"approx_age": -1}, "approx_age"),
        ({"approx_age": 101}, "approx_age"),
        ({"name": "x" * 121}, "name"),
        ({"clothing": "x" * 501}, "clothing"),
        ({"sex": "other"}, "sex"),
        ({"facts": [{"topic": "Mother's name", "answer": ""}]}, "facts.0.answer"),
        ({"facts": [{"topic": "Mother's name", "answer": "x" * 81}]}, "facts.0.answer"),
        ({"facts": [{"topic": "", "answer": "Sana"}]}, "facts.0.topic"),
        ({"unexpected": True}, "unexpected"),
    ],
)
async def test_invalid_bodies_are_422(
    client: httpx.AsyncClient, overrides: dict[str, object], field: str
) -> None:
    camp = await make_camp()
    volunteer = await make_user(Role.VOLUNTEER, camp)
    from tests.registry.helpers import person_body

    response = await client.post(
        FOUND, json=person_body(**overrides), headers=auth_headers(volunteer)
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert field in [detail["field"] for detail in response.json()["error"]["details"]]


async def test_coordinator_must_choose_an_existing_camp(client: httpx.AsyncClient) -> None:
    coordinator = await make_user(Role.COORDINATOR)

    missing = await register(client, coordinator, expected_status=422)
    assert missing["error"]["code"] == "camp_required"
    assert missing["error"]["details"][0]["field"] == "camp_id"

    unknown = await register(
        client, coordinator, expected_status=422, camp_id="00000000-0000-4000-8000-000000000000"
    )
    assert unknown["error"]["code"] == "camp_not_found"


async def test_volunteer_cannot_see_another_camps_record(client: httpx.AsyncClient) -> None:
    camp_a = await make_camp("Camp A")
    camp_b = await make_camp("Camp B")
    volunteer_a = await make_user(Role.VOLUNTEER, camp_a)
    volunteer_b = await make_user(Role.VOLUNTEER, camp_b)
    record = await register(client, volunteer_a)

    own = await client.get(f"{FOUND}/{record['id']}", headers=auth_headers(volunteer_a))
    assert own.status_code == 200

    for method, path, body in [
        ("GET", f"{FOUND}/{record['id']}", None),
        ("PATCH", f"{FOUND}/{record['id']}", {"name": "Changed"}),
        ("POST", f"{FOUND}/{record['id']}/facts", {"topic": "T", "answer": secret_answer()}),
    ]:
        response = await client.request(method, path, json=body, headers=auth_headers(volunteer_b))
        assert response.status_code == 404, (method, path)
        assert response.json()["error"]["code"] == "not_found"


async def test_volunteer_cannot_change_status(client: httpx.AsyncClient) -> None:
    camp = await make_camp()
    volunteer = await make_user(Role.VOLUNTEER, camp)
    record = await register(client, volunteer)

    response = await client.post(
        f"{FOUND}/{record['id']}/status",
        json={"status": "reunited", "note": "Family came"},
        headers=auth_headers(volunteer),
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


async def test_detail_shows_names_and_fact_topics(client: httpx.AsyncClient) -> None:
    camp = await make_camp("Dadu relief camp")
    volunteer = await make_user(Role.VOLUNTEER, camp, full_name="Bilal Volunteer")
    record = await register(
        client,
        volunteer,
        facts=[
            {"topic": "Mother's name", "answer": secret_answer()},
            {"topic": "A sibling's name", "answer": secret_answer()},
        ],
    )
    coordinator = await make_user(Role.COORDINATOR)

    response = await client.get(f"{FOUND}/{record['id']}", headers=auth_headers(coordinator))

    data = response.json()["data"]
    assert data["camp_name"] == "Dadu relief camp"
    assert data["registered_by_name"] == "Bilal Volunteer"
    assert data["registered_by"] == str(volunteer.id)
    assert [f["topic"] for f in data["facts"]] == ["Mother's name", "A sibling's name"]


async def test_unknown_record_is_404(client: httpx.AsyncClient) -> None:
    admin = await make_user(Role.ADMIN)
    response = await client.get(
        f"{FOUND}/00000000-0000-4000-8000-000000000000", headers=auth_headers(admin)
    )
    assert response.status_code == 404


async def test_edit_recomputes_minor_status_and_variants(client: httpx.AsyncClient) -> None:
    camp = await make_camp()
    volunteer = await make_user(Role.VOLUNTEER, camp)
    record = await register(client, volunteer, name="Zainab", approx_age=30)
    path = f"{FOUND}/{record['id']}"
    headers = auth_headers(volunteer)

    renamed = await client.patch(
        path, json={"name": "Fatima", "approx_age": 12, "clothing": None}, headers=headers
    )
    assert renamed.status_code == 200, renamed.text
    data = renamed.json()["data"]
    assert data["name"] == "Fatima"
    assert data["is_minor"] is True
    assert data["clothing"] is None
    assert data["updated_at"] >= record["updated_at"]

    # The new name is searchable by another spelling; the old one no longer matches.
    assert (await client.get(FOUND, params={"q": "Fatma"}, headers=headers)).json()["meta"][
        "total"
    ] == 1
    assert (await client.get(FOUND, params={"q": "Zenab"}, headers=headers)).json()["meta"][
        "total"
    ] == 0

    unchanged = await client.patch(path, json={"name": "Fatima"}, headers=headers)
    assert unchanged.status_code == 200

    blank = await client.patch(path, json={"sex": None}, headers=headers)
    assert blank.status_code == 422


async def test_edit_that_makes_a_minor_without_facts_is_refused(
    client: httpx.AsyncClient,
) -> None:
    camp = await make_camp()
    coordinator = await make_user(Role.COORDINATOR)
    record = await register(client, coordinator, camp_id=str(camp.id), approx_age=40, facts=[])

    response = await client.patch(
        f"{FOUND}/{record['id']}", json={"approx_age": 10}, headers=auth_headers(coordinator)
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "facts_required_for_minor"


async def test_fact_topics(client: httpx.AsyncClient) -> None:
    camp = await make_camp()
    volunteer = await make_user(Role.VOLUNTEER, camp)
    response = await client.get(f"{FOUND}/fact-topics", headers=auth_headers(volunteer))
    assert response.json()["data"] == [
        "Mother's name",
        "Father's name",
        "A sibling's name",
        "Home village or mohalla",
        "A grandparent's name",
        "A family nickname",
    ]


async def test_registry_requires_login(client: httpx.AsyncClient) -> None:
    assert (await client.get(FOUND)).status_code == 401
    assert (await client.post(FOUND, json={})).status_code == 401
