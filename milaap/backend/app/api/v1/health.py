"""``GET /health``: live status of the API, its database and its configured integrations."""

import logging
import time
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy import func, select, text

from app import __version__
from app.agents.llm import get_model
from app.api.deps import SessionDep, get_current_user
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import get_engine
from app.models.enums import Role
from app.models.job import Job
from app.worker.runner import get_worker_heartbeat

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])
_optional_bearer = HTTPBearer(auto_error=False)


class DatabaseHealth(BaseModel):
    ok: bool
    latency_ms: float | None
    error: str | None


class LlmHealth(BaseModel):
    provider: str
    model: str | None
    configured: bool
    fallback_model: str
    reachable: bool | None = None


class SmsGatewayHealth(BaseModel):
    configured: bool
    test_page_enabled: bool


class WorkerHealth(BaseModel):
    enabled: bool
    last_heartbeat: datetime | None = None
    queued: int = 0
    running: int = 0
    dead: int = 0


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    environment: str
    database: DatabaseHealth
    llm: LlmHealth
    sms_gateway: SmsGatewayHealth
    worker: WorkerHealth


class HealthResponse(BaseModel):
    data: Health


async def _check_database() -> DatabaseHealth:
    started = time.perf_counter()
    try:
        async with get_engine().connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception as exc:
        # Only the class name: driver messages can echo connection details.
        logger.warning("Database health check failed", extra={"error": type(exc).__name__})
        return DatabaseHealth(ok=False, latency_ms=None, error=type(exc).__name__)
    latency_ms = round((time.perf_counter() - started) * 1000, 1)
    return DatabaseHealth(ok=True, latency_ms=latency_ms, error=None)


async def _check_llm_reachable() -> bool:
    try:
        await get_model().complete(
            [{"role": "user", "content": "Reply with OK."}],
            tools=[],
            tool_choice="none",
        )
        return True
    except Exception:
        return False


@router.get("/health", response_model=HealthResponse)
async def health(
    session: SessionDep,
    deep: bool = False,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_optional_bearer)] = None,
) -> HealthResponse:
    settings = get_settings()
    reachable: bool | None = None
    if deep:
        user = await get_current_user(session, credentials)
        if user.role is not Role.ADMIN:
            raise AppError("forbidden", "You don't have permission to do that.", 403)
        reachable = await _check_llm_reachable()
    database = await _check_database()
    job_counts: dict[str, int] = {}
    if database.ok:
        try:
            rows = (
                await session.execute(select(Job.status, func.count(Job.id)).group_by(Job.status))
            ).all()
            job_counts = {status.value: int(cnt) for status, cnt in rows}
        except Exception:
            job_counts = {}
    return HealthResponse(
        data=Health(
            status="ok" if database.ok else "degraded",
            version=__version__,
            environment=settings.app_env,
            database=database,
            llm=LlmHealth(
                provider=settings.llm_provider,
                model=settings.llm_model or None,
                configured=settings.llm_configured,
                fallback_model=settings.llm_fallback_model,
                reachable=reachable,
            ),
            sms_gateway=SmsGatewayHealth(
                configured=settings.sms_gateway_configured,
                test_page_enabled=settings.sms_test_page_enabled,
            ),
            worker=WorkerHealth(
                enabled=settings.worker_enabled,
                last_heartbeat=get_worker_heartbeat(),
                queued=job_counts.get("queued", 0),
                running=job_counts.get("running", 0),
                dead=job_counts.get("dead", 0),
            ),
        )
    )
