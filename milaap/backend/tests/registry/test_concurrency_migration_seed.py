"""Reference numbers under concurrency, the migration in both directions, and the seed."""

import asyncio
import os
import subprocess
import sys

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import dispose_engine, get_engine
from app.models.camp import Camp
from app.models.enums import Role
from app.models.found_person import FoundPerson, FoundStatus
from app.models.private_fact import PrivateFact
from app.models.user import User
from tests.conftest import BACKEND_DIR, TEST_DATABASE_URL, SecretLeakRecorder, run_alembic
from tests.factories import auth_headers, make_camp, make_user
from tests.registry.helpers import FOUND, person_body

SEED_PASSWORD = "seed-password-for-tests-only"


async def test_ref_no_is_unique_under_concurrent_registrations(
    client: httpx.AsyncClient,
) -> None:
    camp = await make_camp()
    volunteer = await make_user(Role.VOLUNTEER, camp)
    headers = auth_headers(volunteer)

    responses = await asyncio.gather(
        *(
            client.post(FOUND, json=person_body(name=f"Person {i}"), headers=headers)
            for i in range(10)
        )
    )

    assert [r.status_code for r in responses] == [201] * 10
    refs = {r.json()["data"]["ref_no"] for r in responses}
    assert refs == {f"FP-{n:04d}" for n in range(1, 11)}


async def _tables() -> set[str]:
    async with get_engine().connect() as connection:
        result = await connection.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        )
        return set(result.scalars())


async def test_migration_downgrade_and_upgrade() -> None:
    await dispose_engine()
    down = run_alembic("downgrade", "0002_kernel")
    assert down.returncode == 0, down.stderr
    tables = await _tables()
    assert "found_persons" not in tables
    assert "private_facts" not in tables
    assert {"users", "camps", "audit_log"} <= tables
    await dispose_engine()

    up = run_alembic("upgrade", "head")
    assert up.returncode == 0, up.stderr
    assert {"found_persons", "private_facts"} <= await _tables()
    current = run_alembic("current")
    assert "0003_registry (head)" in current.stdout


def _seed(password: str | None) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "DATABASE_URL": TEST_DATABASE_URL}
    env.pop("SEED_PASSWORD", None)
    if password is not None:
        env["SEED_PASSWORD"] = password
    return subprocess.run(
        [sys.executable, "-m", "scripts.seed_registry"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )


async def _counts(session: AsyncSession) -> tuple[int, int, int, int]:
    camps = await session.scalar(select(func.count()).select_from(Camp))
    users = await session.scalar(select(func.count()).select_from(User))
    people = await session.scalar(select(func.count()).select_from(FoundPerson))
    facts = await session.scalar(select(func.count()).select_from(PrivateFact))
    return int(camps or 0), int(users or 0), int(people or 0), int(facts or 0)


async def test_seed_refuses_without_password(db_session: AsyncSession) -> None:
    result = _seed(None)
    assert result.returncode != 0
    assert "SEED_PASSWORD" in result.stderr
    assert await _counts(db_session) == (0, 0, 0, 0)


async def test_seed_is_idempotent(
    db_session: AsyncSession, leak_recorder: SecretLeakRecorder
) -> None:
    first = _seed(SEED_PASSWORD)
    leak_recorder.record(first.stdout + first.stderr)
    assert first.returncode == 0, first.stderr
    assert "People: 30 created" in first.stdout
    counts = await _counts(db_session)
    assert counts[:3] == (3, 5, 30)
    assert counts[3] >= 30

    second = _seed(SEED_PASSWORD)
    leak_recorder.record(second.stdout + second.stderr)
    assert second.returncode == 0, second.stderr
    assert "People: 0 created, 30 already present" in second.stdout
    assert await _counts(db_session) == counts
    assert SEED_PASSWORD not in first.stdout + first.stderr + second.stdout + second.stderr

    ali = await db_session.scalar(
        select(FoundPerson).where(FoundPerson.notes.like("Synthetic demo record SEED-01.%"))
    )
    assert ali is not None
    assert (ali.name, ali.approx_age, ali.stated_village) == ("Ali", 9, "Johi")
    assert (ali.clothing, ali.marks, ali.is_minor) == ("Blue shirt", "Scar on left hand", True)
    camp = await db_session.get(Camp, ali.camp_id)
    assert camp is not None
    assert camp.name == "Dadu relief camp"
    topics = (
        await db_session.scalars(
            select(PrivateFact.topic).where(PrivateFact.found_person_id == ali.id)
        )
    ).all()
    assert topics == ["Younger sister's name"]
    statuses = set((await db_session.scalars(select(FoundPerson.status).distinct())).all())
    assert statuses == {FoundStatus.IN_CARE, FoundStatus.REUNITED, FoundStatus.TRANSFERRED}
