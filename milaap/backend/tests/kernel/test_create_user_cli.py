"""``python -m scripts.create_user``: password from stdin or getpass, never from arguments."""

import os
import subprocess
import sys

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_password
from app.models.audit import AuditLog
from app.models.enums import Role
from app.models.user import User
from scripts import create_user as cli
from tests.conftest import BACKEND_DIR, TEST_DATABASE_URL
from tests.factories import make_camp

PASSWORD = "cli-password-long-enough"


def _run(*args: str, stdin: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "scripts.create_user", *args],
        cwd=BACKEND_DIR,
        input=stdin,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        env={**os.environ, "DATABASE_URL": TEST_DATABASE_URL},
    )


async def test_cli_creates_admin_with_password_from_stdin(db_session: AsyncSession) -> None:
    result = _run(
        "--email",
        "Head.Admin@Milaap.test",
        "--name",
        "Head Admin",
        "--role",
        "admin",
        stdin=PASSWORD + "\n",
    )

    assert result.returncode == 0, result.stderr
    assert "Created admin head.admin@milaap.test" in result.stdout
    assert PASSWORD not in result.stdout + result.stderr

    user = await db_session.scalar(select(User).where(User.email == "head.admin@milaap.test"))
    assert user is not None
    assert user.role is Role.ADMIN
    assert verify_password(PASSWORD, user.password_hash)
    audit = await db_session.scalar(select(AuditLog).where(AuditLog.action == "user_created"))
    assert audit is not None
    assert PASSWORD not in str(audit.details)


async def test_cli_refuses_duplicates_unless_update(db_session: AsyncSession) -> None:
    args = ("--email", "dup@milaap.test", "--name", "First", "--role", "coordinator")
    assert _run(*args, stdin=PASSWORD + "\n").returncode == 0

    again = _run(*args, stdin=PASSWORD + "\n")
    assert again.returncode == 1
    assert "already exists" in again.stderr

    updated = _run(
        "--email",
        "dup@milaap.test",
        "--name",
        "Second",
        "--role",
        "admin",
        "--update",
        stdin="a-brand-new-password\n",
    )
    assert updated.returncode == 0, updated.stderr
    assert "Updated admin" in updated.stdout
    user = await db_session.scalar(select(User).where(User.email == "dup@milaap.test"))
    assert user is not None
    assert user.full_name == "Second"
    assert verify_password("a-brand-new-password", user.password_hash)


@pytest.mark.parametrize(
    ("args", "stdin", "message"),
    [
        (
            ("--email", "v@milaap.test", "--name", "V", "--role", "volunteer"),
            PASSWORD,
            "Volunteers must belong to a camp",
        ),
        (
            ("--email", "s@milaap.test", "--name", "S", "--role", "admin"),
            "short",
            "at least 12 characters",
        ),
        (("--email", "bad-email", "--name", "B", "--role", "admin"), PASSWORD, "valid email"),
        (
            (
                "--email",
                "c@milaap.test",
                "--name",
                "C",
                "--role",
                "volunteer",
                "--camp-id",
                "00000000-0000-0000-0000-000000000000",
            ),
            PASSWORD,
            "No camp has id",
        ),
    ],
)
def test_cli_rejects_bad_input(args: tuple[str, ...], stdin: str, message: str) -> None:
    result = _run(*args, stdin=stdin + "\n")
    assert result.returncode != 0
    assert message in result.stderr


async def test_cli_volunteer_with_camp_in_process(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    camp = await make_camp("CLI camp")
    passwords = iter([PASSWORD, PASSWORD])
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: next(passwords))

    code = await cli._main(
        [
            "--email",
            "vol@milaap.test",
            "--name",
            "Vol",
            "--role",
            "volunteer",
            "--camp-id",
            str(camp.id),
        ]
    )

    assert code == 0
    user = await db_session.scalar(select(User).where(User.email == "vol@milaap.test"))
    assert user is not None
    assert user.camp_id == camp.id


async def test_cli_getpass_mismatch(monkeypatch: pytest.MonkeyPatch) -> None:
    passwords = iter([PASSWORD, PASSWORD + "-typo"])
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: next(passwords))
    code = await cli._main(["--email", "m@milaap.test", "--name", "M", "--role", "admin"])
    assert code == 1
