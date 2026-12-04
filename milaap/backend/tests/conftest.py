"""Shared test setup. Every test that touches a database uses the Neon `test` branch.

The run stops before any test executes unless TEST_DATABASE_URL is set (environment or
backend/.env) and differs from DATABASE_URL, so tests can never touch the `main` branch.

Fixtures for feature tests: ``db_session`` (a session on the test database) and ``clean_db``
(truncates every table except ``alembic_version``). Feature test folders opt in to a clean
database per test with an autouse fixture that depends on ``clean_db``.
Object factories live in ``tests/factories.py``.
"""

import logging
import os
import secrets
import subprocess
import sys
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

BACKEND_DIR = Path(__file__).resolve().parent.parent


class _TestEnvironment(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    test_database_url: str = ""
    database_url: str = ""


def _normalised(url: str) -> str:
    return make_url(url.strip()).set(drivername="postgresql").render_as_string(hide_password=False)


_env = _TestEnvironment()
if not _env.test_database_url.strip():
    pytest.exit(
        "TEST_DATABASE_URL is not set. Put the Neon `test` branch direct connection string in "
        "backend/.env (or the environment). Tests never run against DATABASE_URL.",
        returncode=2,
    )
if _env.database_url.strip() and _normalised(_env.test_database_url) == _normalised(
    _env.database_url
):
    pytest.exit(
        "TEST_DATABASE_URL is identical to DATABASE_URL. Point it at the Neon `test` branch so "
        "the tests cannot touch `main`.",
        returncode=2,
    )

TEST_DATABASE_URL = _env.test_database_url.strip()
TEST_DATABASE_PASSWORD = make_url(TEST_DATABASE_URL).password or ""

# Must happen before the app is imported: the app reads settings at import time.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["APP_ENV"] = "test"
os.environ["LLM_PROVIDER"] = "scripted"
# Fresh secrets for every run: tests never depend on (or leak) the developer's real keys.
os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)
os.environ["DATA_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
os.environ["PHONE_HASH_KEY"] = secrets.token_urlsafe(48)

from app.core.config import get_settings  # noqa: E402
from app.core.logging import JsonFormatter  # noqa: E402
from app.db.session import dispose_engine, get_engine, get_sessionmaker  # noqa: E402

get_settings.cache_clear()

from app.main import app as default_app  # noqa: E402


class SecretLeakRecorder:
    """Collects every response body, log line and migration output produced during the run."""

    def __init__(self) -> None:
        self.texts: list[str] = []

    def record(self, text: str) -> None:
        self.texts.append(text)


class _RecordingHandler(logging.Handler):
    def __init__(self, recorder: SecretLeakRecorder) -> None:
        super().__init__(level=logging.DEBUG)
        self.recorder = recorder
        self.setFormatter(JsonFormatter())

    def emit(self, record: logging.LogRecord) -> None:
        self.recorder.record(self.format(record))


_recorder = SecretLeakRecorder()


@pytest.fixture(scope="session")
def leak_recorder() -> Iterator[SecretLeakRecorder]:
    handler = _RecordingHandler(_recorder)
    root = logging.getLogger()
    root.addHandler(handler)
    yield _recorder
    root.removeHandler(handler)


def run_alembic(*args: str, url: str = TEST_DATABASE_URL) -> subprocess.CompletedProcess[str]:
    """Run Alembic against the Neon `test` branch, exactly as a developer would."""
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "-x", f"url={url}", *args],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    _recorder.record(result.stdout)
    _recorder.record(result.stderr)
    return result


@pytest.fixture(scope="session", autouse=True)
async def migrated_test_database(leak_recorder: SecretLeakRecorder) -> AsyncIterator[None]:
    result = run_alembic("upgrade", "head")
    if result.returncode != 0:
        pytest.exit(f"Migrating the Neon test branch failed:\n{result.stderr}", returncode=3)
    yield
    await dispose_engine()


async def _record_response(response: httpx.Response) -> None:
    await response.aread()
    _recorder.record(response.text)


def make_client(application: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application),
        base_url="http://testserver",
        event_hooks={"response": [_record_response]},
    )


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    async with make_client(default_app) as http_client:
        yield http_client


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session:
        yield session


async def truncate_all_tables() -> None:
    """Empty every table except ``alembic_version``, resetting identities, in one statement."""
    async with get_engine().begin() as connection:
        names = (
            await connection.execute(
                text(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
                )
            )
        ).scalars()
        quoted = ", ".join(f'"{name}"' for name in names)
        if quoted:
            await connection.execute(text(f"TRUNCATE {quoted} RESTART IDENTITY CASCADE"))


@pytest.fixture
async def clean_db() -> None:
    await truncate_all_tables()
