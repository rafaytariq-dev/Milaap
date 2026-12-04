"""Admin management of staff accounts and camps."""

import httpx
import pytest

from app.models.enums import Role
from tests.factories import DEFAULT_PASSWORD, auth_headers, make_camp, make_user

USERS = "/api/v1/users"
CAMPS = "/api/v1/camps"
NEW_PASSWORD = "a-fresh-password-for-tests"


async def _login(client: httpx.AsyncClient, email: str, password: str) -> httpx.Response:
    return await client.post("/api/v1/auth/login", json={"email": email, "password": password})


async def test_admin_creates_lists_updates_and_resets(client: httpx.AsyncClient) -> None:
    admin = await make_user(Role.ADMIN, full_name="Zara Admin")
    camp = await make_camp("Dadu relief camp")
    headers = auth_headers(admin)

    created = await client.post(
        USERS,
        json={
            "email": " New.Volunteer@Milaap.test ",
            "full_name": "Nadia Volunteer",
            "role": "volunteer",
            "camp_id": str(camp.id),
            "password": NEW_PASSWORD,
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    user = created.json()["data"]
    assert user["email"] == "new.volunteer@milaap.test"
    assert user["camp_name"] == "Dadu relief camp"
    assert user["is_active"] is True
    assert "password" not in created.text
    assert NEW_PASSWORD not in created.text
    assert (await _login(client, user["email"], NEW_PASSWORD)).status_code == 200

    listing = await client.get(USERS, headers=headers)
    assert [u["full_name"] for u in listing.json()["data"]] == ["Nadia Volunteer", "Zara Admin"]
    assert listing.json()["meta"]["total"] == 2
    assert (await client.get(USERS, params={"role": "admin"}, headers=headers)).json()["meta"][
        "total"
    ] == 1
    by_camp = await client.get(USERS, params={"camp_id": str(camp.id)}, headers=headers)
    assert [u["id"] for u in by_camp.json()["data"]] == [user["id"]]
    by_q = await client.get(USERS, params={"q": "NADIA"}, headers=headers)
    assert by_q.json()["meta"]["total"] == 1
    by_email = await client.get(USERS, params={"q": "new.vol"}, headers=headers)
    assert by_email.json()["meta"]["total"] == 1
    wildcard = await client.get(USERS, params={"q": "%"}, headers=headers)
    assert wildcard.json()["meta"]["total"] == 0
    paged = await client.get(USERS, params={"page": 2, "page_size": 1}, headers=headers)
    assert paged.json()["meta"] == {"page": 2, "page_size": 1, "total": 2}
    assert len(paged.json()["data"]) == 1

    other_camp = await make_camp("Johi relief camp")
    updated = await client.patch(
        f"{USERS}/{user['id']}",
        json={"full_name": "Nadia B.", "camp_id": str(other_camp.id), "role": "coordinator"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["camp_name"] == "Johi relief camp"
    assert updated.json()["data"]["role"] == "coordinator"

    reset = await client.post(
        f"{USERS}/{user['id']}/reset-password",
        json={"password": "another-long-password"},
        headers=headers,
    )
    assert reset.status_code == 200
    assert (await _login(client, user["email"], NEW_PASSWORD)).status_code == 401
    assert (await _login(client, user["email"], "another-long-password")).status_code == 200


async def test_duplicate_email_is_409(client: httpx.AsyncClient) -> None:
    admin = await make_user(Role.ADMIN, email="taken@milaap.test")
    response = await client.post(
        USERS,
        json={
            "email": "TAKEN@milaap.test",
            "full_name": "Someone",
            "role": "coordinator",
            "password": NEW_PASSWORD,
        },
        headers=auth_headers(admin),
    )
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "email_taken"
    assert error["details"][0]["field"] == "email"


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"password": "short"}, "password"),
        ({"role": "volunteer"}, "camp_id"),
        ({"email": "not-an-email"}, "email"),
        ({"full_name": ""}, "full_name"),
        ({"role": "superuser"}, "role"),
    ],
)
async def test_invalid_new_user_is_422(
    client: httpx.AsyncClient, body: dict[str, str], field: str
) -> None:
    admin = await make_user(Role.ADMIN)
    payload = {
        "email": "fresh@milaap.test",
        "full_name": "Fresh",
        "role": "coordinator",
        "password": NEW_PASSWORD,
        **body,
    }
    response = await client.post(USERS, json=payload, headers=auth_headers(admin))
    assert response.status_code == 422
    assert field in [d["field"] for d in response.json()["error"]["details"]]


async def test_unknown_camp_is_422(client: httpx.AsyncClient) -> None:
    admin = await make_user(Role.ADMIN)
    response = await client.post(
        USERS,
        json={
            "email": "v@milaap.test",
            "full_name": "V",
            "role": "volunteer",
            "camp_id": "00000000-0000-4000-8000-000000000000",
            "password": NEW_PASSWORD,
        },
        headers=auth_headers(admin),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "camp_not_found"


async def test_admin_cannot_lock_themselves_out(client: httpx.AsyncClient) -> None:
    admin = await make_user(Role.ADMIN)
    path = f"{USERS}/{admin.id}"

    deactivate = await client.patch(path, json={"is_active": False}, headers=auth_headers(admin))
    assert deactivate.status_code == 409
    assert deactivate.json()["error"]["code"] == "cannot_deactivate_self"

    demote = await client.patch(path, json={"role": "coordinator"}, headers=auth_headers(admin))
    assert demote.status_code == 409
    assert demote.json()["error"]["code"] == "cannot_demote_self"

    rename = await client.patch(
        path, json={"full_name": "Still Admin"}, headers=auth_headers(admin)
    )
    assert rename.status_code == 200


async def test_deactivated_user_cannot_log_in(client: httpx.AsyncClient) -> None:
    admin = await make_user(Role.ADMIN)
    coordinator = await make_user(Role.COORDINATOR)
    assert (await _login(client, coordinator.email, DEFAULT_PASSWORD)).status_code == 200

    response = await client.patch(
        f"{USERS}/{coordinator.id}", json={"is_active": False}, headers=auth_headers(admin)
    )
    assert response.json()["data"]["is_active"] is False

    login = await _login(client, coordinator.email, DEFAULT_PASSWORD)
    assert login.status_code == 403
    assert login.json()["error"]["code"] == "account_disabled"
    assert (
        await client.get("/api/v1/auth/me", headers=auth_headers(coordinator))
    ).status_code == 401

    reactivated = await client.patch(
        f"{USERS}/{coordinator.id}", json={"is_active": True}, headers=auth_headers(admin)
    )
    assert reactivated.json()["data"]["is_active"] is True
    assert (await _login(client, coordinator.email, DEFAULT_PASSWORD)).status_code == 200


async def test_changing_role_to_volunteer_needs_a_camp(client: httpx.AsyncClient) -> None:
    admin = await make_user(Role.ADMIN)
    coordinator = await make_user(Role.COORDINATOR)
    path = f"{USERS}/{coordinator.id}"

    response = await client.patch(path, json={"role": "volunteer"}, headers=auth_headers(admin))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "camp_required"

    volunteer = await make_user(Role.VOLUNTEER, await make_camp())
    remove_camp = await client.patch(
        f"{USERS}/{volunteer.id}", json={"camp_id": None}, headers=auth_headers(admin)
    )
    assert remove_camp.status_code == 422


async def test_unknown_user_is_404(client: httpx.AsyncClient) -> None:
    admin = await make_user(Role.ADMIN)
    missing = "00000000-0000-4000-8000-000000000000"
    headers = auth_headers(admin)
    assert (await client.patch(f"{USERS}/{missing}", json={}, headers=headers)).status_code == 404
    reset = await client.post(
        f"{USERS}/{missing}/reset-password", json={"password": NEW_PASSWORD}, headers=headers
    )
    assert reset.status_code == 404


@pytest.mark.parametrize("role", [Role.COORDINATOR, Role.VOLUNTEER])
async def test_non_admins_cannot_manage_users_or_camps(
    client: httpx.AsyncClient, role: Role
) -> None:
    camp = await make_camp()
    user = await make_user(role, camp if role is Role.VOLUNTEER else None)
    headers = auth_headers(user)
    calls = [
        ("GET", USERS, None),
        ("POST", USERS, {}),
        ("PATCH", f"{USERS}/{user.id}", {}),
        ("POST", f"{USERS}/{user.id}/reset-password", {"password": NEW_PASSWORD}),
        ("POST", CAMPS, {"name": "X", "district": "Y"}),
        ("PATCH", f"{CAMPS}/{camp.id}", {"name": "X"}),
    ]
    for method, path, body in calls:
        response = await client.request(method, path, json=body, headers=headers)
        assert response.status_code == 403, (method, path)


async def test_camp_create_edit_and_duplicates(client: httpx.AsyncClient) -> None:
    admin = await make_user(Role.ADMIN)
    headers = auth_headers(admin)

    created = await client.post(
        CAMPS,
        json={"name": " Mehar relief camp ", "district": "Dadu", "address_text": " "},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    camp = created.json()["data"]
    assert camp["name"] == "Mehar relief camp"
    assert camp["address_text"] is None

    listed = await client.get(CAMPS, headers=headers)
    assert [c["name"] for c in listed.json()["data"]] == ["Mehar relief camp"]

    duplicate = await client.post(
        CAMPS, json={"name": "MEHAR RELIEF CAMP", "district": "Dadu"}, headers=headers
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "camp_name_taken"

    edited = await client.patch(
        f"{CAMPS}/{camp['id']}",
        json={"district": "Kamber", "address_text": "Near the bypass"},
        headers=headers,
    )
    assert edited.status_code == 200
    assert edited.json()["data"]["district"] == "Kamber"
    assert edited.json()["data"]["address_text"] == "Near the bypass"

    other = await make_camp("Johi relief camp")
    clash = await client.patch(
        f"{CAMPS}/{other.id}", json={"name": "Mehar Relief Camp"}, headers=headers
    )
    assert clash.status_code == 409

    same_name = await client.patch(
        f"{CAMPS}/{camp['id']}", json={"name": "Mehar relief camp"}, headers=headers
    )
    assert same_name.status_code == 200

    empty = await client.patch(f"{CAMPS}/{camp['id']}", json={"name": None}, headers=headers)
    assert empty.status_code == 422
    missing = await client.patch(
        f"{CAMPS}/00000000-0000-4000-8000-000000000000", json={"name": "Z"}, headers=headers
    )
    assert missing.status_code == 404
