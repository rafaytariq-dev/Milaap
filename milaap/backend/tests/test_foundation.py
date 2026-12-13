"""Foundation tests against the real Neon `test` branch."""

from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from fastapi import APIRouter, FastAPI
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app import __version__
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import dispose_engine, get_engine
from app.main import create_app
from tests.conftest import (
    TEST_DATABASE_PASSWORD,
    TEST_DATABASE_URL,
    SecretLeakRecorder,
    make_client,
    run_alembic,
)

UNREACHABLE_DATABASE_URL = "postgresql://milaap:unreachable-pw@127.0.0.1:1/milaap"


async def _pg_trgm_installed() -> bool:
    async with get_engine().connect() as connection:
        result = await connection.execute(
            text("SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm'")
        )
        return result.scalar() == 1


# 1
async def test_health_reports_ok_against_neon(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.headers["X-Request-ID"]
    data = response.json()["data"]
    assert data["status"] == "ok"
    assert data["version"] == "0.1.0"
    assert data["environment"] == "test"
    assert data["database"]["ok"] is True
    assert data["database"]["latency_ms"] > 0
    assert data["database"]["error"] is None
    assert data["llm"]["provider"] == "scripted"
    assert data["llm"]["configured"] is True
    assert data["llm"]["fallback_model"] == "qwen2.5:3b"
    assert data["sms_gateway"] == {"configured": False, "test_page_enabled": False}


async def test_root_reports_api_status_and_docs_url(client: httpx.AsyncClient) -> None:
    response = await client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "message": "Welcome to Milaap API",
        "status": "running",
        "version": __version__,
        "docs": "/api/v1/docs",
    }


async def test_request_id_from_client_is_echoed(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"X-Request-ID": "case-desk-42"})
    assert response.headers["X-Request-ID"] == "case-desk-42"


# 2
@pytest.fixture
async def unreachable_database_app(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[FastAPI]:
    monkeypatch.setenv("DATABASE_URL", UNREACHABLE_DATABASE_URL)
    get_settings.cache_clear()
    await dispose_engine()
    yield create_app()
    await dispose_engine()
    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    get_settings.cache_clear()


async def test_health_is_degraded_when_database_unreachable(
    unreachable_database_app: FastAPI,
) -> None:
    async with make_client(unreachable_database_app) as http_client:
        response = await http_client.get("/api/v1/health")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "degraded"
    assert data["database"]["ok"] is False
    assert data["database"]["latency_ms"] is None
    assert data["database"]["error"]
    assert "unreachable-pw" not in response.text


async def test_health_recovers_after_degraded_test(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    assert response.json()["data"]["status"] == "ok"


# 3
async def test_direct_database_connectivity_and_pg_trgm() -> None:
    async with get_engine().connect() as connection:
        assert (await connection.execute(text("SELECT 1"))).scalar() == 1
    assert await _pg_trgm_installed()


# 4
def test_settings_load_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("LOG_LEVEL", "debug")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173, https://milaap.example.org")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("LLM_API_KEY", "AIza-env-secret")

    settings = Settings(_env_file=None)

    assert settings.app_env == "production"
    assert settings.log_level == "DEBUG"
    assert settings.cors_origins == ["http://localhost:5173", "https://milaap.example.org"]
    assert settings.llm_model == "gemini-2.5-flash"
    assert settings.llm_configured is True
    assert settings.llm_api_key.get_secret_value() == "AIza-env-secret"
    assert "AIza-env-secret" not in repr(settings)


# 5
def test_settings_load_from_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("DATABASE_URL", "APP_ENV", "LLM_PROVIDER", "CORS_ORIGINS", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DATABASE_URL=postgresql://u:file-pw@localhost/milaap\n"
        "APP_ENV=development\n"
        "LLM_PROVIDER=ollama\n"
        "LLM_MODEL=qwen2.5:3b\n"
        "CORS_ORIGINS=http://a.test,http://b.test\n"
        "SMS_GATEWAY_URL=http://192.168.1.50:8080\n"
        "SMS_WEBHOOK_SECRET=hook-secret\n",
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)

    assert settings.database_url.get_secret_value() == "postgresql://u:file-pw@localhost/milaap"
    assert settings.llm_provider == "ollama"
    assert settings.llm_configured is True
    assert settings.cors_origins == ["http://a.test", "http://b.test"]
    assert settings.sms_gateway_configured is True
    assert "file-pw" not in repr(settings)
    assert "hook-secret" not in repr(settings)


# 6
def test_gemini_without_key_is_not_configured() -> None:
    settings = Settings(
        database_url=SecretStr("postgresql://localhost/milaap"),
        llm_provider="gemini",
        llm_model="gemini-2.5-flash",
        llm_api_key=SecretStr(""),
        _env_file=None,
    )
    assert settings.llm_configured is False


def test_ollama_without_model_is_not_configured() -> None:
    settings = Settings(
        database_url=SecretStr("postgresql://localhost/milaap"),
        llm_provider="ollama",
        llm_model="",
        _env_file=None,
    )
    assert settings.llm_configured is False


# 7
async def test_cors_preflight_allows_configured_origin(client: httpx.AsyncClient) -> None:
    response = await client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization, X-Request-ID",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


async def test_cors_preflight_refuses_other_origin(client: httpx.AsyncClient) -> None:
    response = await client.options(
        "/api/v1/health",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


async def test_cors_exposes_request_id(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert "x-request-id" in response.headers["access-control-expose-headers"].lower()


# 8
async def test_unknown_route_returns_not_found_envelope(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "not_found", "message": "Not Found", "details": None}
    }


async def test_wrong_method_returns_method_not_allowed(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/v1/health")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


# 9
@pytest.fixture
async def probe_client() -> AsyncIterator[httpx.AsyncClient]:
    probe = APIRouter(prefix="/probe")

    @probe.get("/app-error")
    async def app_error() -> None:
        raise AppError("case_conflict", "This case is already closed.", 409, {"case_id": "C-1"})

    @probe.get("/crash")
    async def crash() -> None:
        raise RuntimeError("internal detail that must stay on the server")

    @probe.get("/items")
    async def items(limit: int) -> dict[str, int]:
        return {"limit": limit}

    application = create_app()
    application.include_router(probe, prefix=get_settings().api_prefix)
    async with make_client(application) as http_client:
        yield http_client


async def test_app_error_returns_full_envelope(probe_client: httpx.AsyncClient) -> None:
    response = await probe_client.get("/api/v1/probe/app-error")
    assert response.status_code == 409
    assert response.json() == {
        "error": {
            "code": "case_conflict",
            "message": "This case is already closed.",
            "details": {"case_id": "C-1"},
        }
    }


async def test_unexpected_exception_returns_generic_500(
    probe_client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    response = await probe_client.get(
        "/api/v1/probe/crash", headers={"Origin": "http://localhost:5173"}
    )
    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "internal_error",
            "message": "An unexpected error occurred.",
            "details": None,
        }
    }
    assert "internal detail" not in response.text
    assert "Traceback" not in response.text
    assert response.headers["X-Request-ID"]
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    # The full traceback is logged on the server.
    logged = [r for r in caplog.records if r.getMessage() == "Unhandled error"]
    assert logged
    assert logged[0].exc_info is not None


async def test_invalid_query_parameter_returns_422(probe_client: httpx.AsyncClient) -> None:
    response = await probe_client.get("/api/v1/probe/items", params={"limit": "many"})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["field"] == "limit"
    assert error["details"][0]["message"]


async def test_missing_query_parameter_returns_422(probe_client: httpx.AsyncClient) -> None:
    response = await probe_client.get("/api/v1/probe/items")
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "limit"


# 10
async def test_migrations_downgrade_and_upgrade_on_test_branch() -> None:
    # Release pooled connections so DROP EXTENSION is not waiting on our own sessions.
    await dispose_engine()

    downgrade = run_alembic("downgrade", "base")
    assert downgrade.returncode == 0, downgrade.stderr
    assert not await _pg_trgm_installed()
    await dispose_engine()

    upgrade = run_alembic("upgrade", "head")
    assert upgrade.returncode == 0, upgrade.stderr
    assert await _pg_trgm_installed()

    current = run_alembic("current")
    assert current.returncode == 0, current.stderr
    # Whatever the newest revision is, the branch must be on it.
    assert "(head)" in current.stdout


def test_alembic_refuses_pooled_url() -> None:
    url = make_url(TEST_DATABASE_URL)
    host = url.host or "localhost"
    pooled_host = host.replace(".", "-pooler.", 1) if "." in host else f"{host}-pooler"
    pooled = url.set(host=pooled_host).render_as_string(hide_password=False)

    result = run_alembic("current", url=pooled)

    assert result.returncode != 0
    assert "direct connection string" in result.stderr


# 11 (keep last: inspects everything the run produced)
def test_no_output_contains_database_password(leak_recorder: SecretLeakRecorder) -> None:
    assert TEST_DATABASE_PASSWORD, "The test database URL has no password to check for."
    assert leak_recorder.texts, "Nothing was recorded; the leak check would be meaningless."
    leaks = [entry for entry in leak_recorder.texts if TEST_DATABASE_PASSWORD in entry]
    assert leaks == []
