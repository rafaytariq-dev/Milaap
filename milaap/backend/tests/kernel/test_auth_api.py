"""Login, /auth/me, role checks, the camps list and the audit rows they leave."""

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import jwt
import pytest
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_roles
from app.core.config import get_settings
from app.core.security import JWT_ALGORITHM, create_access_token
from app.main import create_app
from app.models.audit import AuditLog
from app.models.enums import ActorType, Role
from app.schemas.auth import CurrentUser
from tests.conftest import SecretLeakRecorder, make_client
from tests.factories import DEFAULT_PASSWORD, auth_headers, make_camp, make_user


async def _login(client: httpx.AsyncClient, email: str, password: str) -> httpx.Response:
    return await client.post("/api/v1/auth/login", json={"email": email, "password": password})


async def _audit_rows(session: AsyncSession, action: str) -> list[AuditLog]:
    return list((await session.scalars(select(AuditLog).where(AuditLog.action == action))).all())


async def test_login_success_returns_token_and_user(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    camp = await make_camp("Dadu relief camp")
    user = await make_user(Role.VOLUNTEER, camp, email="Desk.Volunteer@Milaap.test")

    response = await _login(client, "  DESK.volunteer@milaap.test ", DEFAULT_PASSWORD)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == get_settings().jwt_expire_minutes * 60
    assert data["user"] == {
        "id": str(user.id),
        "email": "desk.volunteer@milaap.test",
        "full_name": user.full_name,
        "role": "volunteer",
        "camp_id": str(camp.id),
    }
    assert "password" not in response.text
    me = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"}
    )
    assert me.json()["data"]["id"] == str(user.id)

    rows = await _audit_rows(db_session, "login_succeeded")
    assert len(rows) == 1
    assert rows[0].actor_type is ActorType.USER
    assert rows[0].actor_id == user.id
    assert rows[0].entity_id == str(user.id)


async def test_wrong_password_and_unknown_email_look_identical(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    user = await make_user(Role.ADMIN)

    wrong_password = await _login(client, user.email, "not-the-right-password")
    unknown_email = await _login(client, "nobody@milaap.test", "not-the-right-password")

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert wrong_password.json()["error"]["code"] == "invalid_credentials"

    failures = await _audit_rows(db_session, "login_failed")
    reasons = sorted(row.details["reason"] for row in failures)
    assert reasons == ["unknown_email", "wrong_password"]
    for row in failures:
        assert "not-the-right-password" not in str(row.details)


async def test_inactive_user_cannot_log_in(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    user = await make_user(Role.COORDINATOR, is_active=False)

    response = await _login(client, user.email, DEFAULT_PASSWORD)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "account_disabled"
    rows = await _audit_rows(db_session, "login_failed")
    assert [row.details["reason"] for row in rows] == ["account_disabled"]


async def test_inactive_user_with_wrong_password_gets_invalid_credentials(
    client: httpx.AsyncClient,
) -> None:
    user = await make_user(Role.COORDINATOR, is_active=False)
    response = await _login(client, user.email, "wrong-password-entirely")
    assert response.json()["error"]["code"] == "invalid_credentials"


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"email": "not-an-email", "password": "x"}, id="bad-email"),
        pytest.param({"email": "a@b.test", "password": ""}, id="empty-password"),
        pytest.param({"email": "a@b.test"}, id="missing-password"),
    ],
)
async def test_login_validation(client: httpx.AsyncClient, body: dict[str, str]) -> None:
    response = await client.post("/api/v1/auth/login", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


async def test_me_requires_a_valid_token(client: httpx.AsyncClient) -> None:
    user = await make_user(Role.ADMIN)
    expired = jwt.encode(
        {
            "sub": str(user.id),
            "role": "admin",
            "iat": datetime.now(UTC) - timedelta(hours=10),
            "exp": datetime.now(UTC) - timedelta(hours=1),
        },
        get_settings().jwt_secret.get_secret_value(),
        algorithm=JWT_ALGORITHM,
    )
    cases: list[dict[str, str]] = [
        {},
        {"Authorization": "Bearer not-a-token"},
        {"Authorization": f"Basic {create_access_token(user.id, user.role)}"},
        {"Authorization": f"Bearer {expired}"},
        {"Authorization": f"Bearer {create_access_token(uuid.uuid4(), Role.ADMIN)}"},
    ]
    for headers in cases:
        response = await client.get("/api/v1/auth/me", headers=headers)
        assert response.status_code == 401, headers
        assert response.json()["error"]["code"] == "not_authenticated"

    ok = await client.get("/api/v1/auth/me", headers=auth_headers(user))
    assert ok.status_code == 200
    assert ok.json()["data"]["role"] == "admin"
    assert ok.json()["data"]["camp_id"] is None


async def test_token_of_deactivated_user_stops_working(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    user = await make_user(Role.VOLUNTEER, await make_camp())
    headers = auth_headers(user)
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 200

    stored = await db_session.get(type(user), user.id)
    assert stored is not None
    stored.is_active = False
    await db_session.commit()

    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401


@pytest.fixture
async def roles_client() -> AsyncIterator[httpx.AsyncClient]:
    probe = APIRouter(prefix="/probe-roles")

    @probe.get("/admin-or-coordinator")
    async def admin_or_coordinator(
        user: CurrentUser = Depends(require_roles(Role.ADMIN, Role.COORDINATOR)),  # noqa: B008
    ) -> dict[str, str]:
        return {"role": user.role.value}

    application = create_app()
    application.include_router(probe, prefix=get_settings().api_prefix)
    async with make_client(application) as http_client:
        yield http_client


async def test_require_roles(roles_client: httpx.AsyncClient) -> None:
    path = "/api/v1/probe-roles/admin-or-coordinator"
    volunteer = await make_user(Role.VOLUNTEER, await make_camp())
    coordinator = await make_user(Role.COORDINATOR)

    denied = await roles_client.get(path, headers=auth_headers(volunteer))
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "forbidden"

    allowed = await roles_client.get(path, headers=auth_headers(coordinator))
    assert allowed.status_code == 200
    assert allowed.json() == {"role": "coordinator"}

    assert (await roles_client.get(path)).status_code == 401


async def test_camps_list_requires_login_and_is_sorted(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/v1/camps")).status_code == 401

    await make_camp("Mehar relief camp", district="Dadu")
    await make_camp("Dadu relief camp", district="Dadu", address_text="Near the bypass")
    user = await make_user(Role.VOLUNTEER, await make_camp("Johi relief camp"))

    response = await client.get("/api/v1/camps", headers=auth_headers(user))

    assert response.status_code == 200
    camps = response.json()["data"]
    assert [camp["name"] for camp in camps] == [
        "Dadu relief camp",
        "Johi relief camp",
        "Mehar relief camp",
    ]
    assert camps[0]["address_text"] == "Near the bypass"
    assert set(camps[0]) == {"id", "name", "district", "address_text", "created_at", "updated_at"}


def test_no_output_contains_test_password(leak_recorder: SecretLeakRecorder) -> None:
    assert leak_recorder.texts
    assert [text for text in leak_recorder.texts if DEFAULT_PASSWORD in text] == []
