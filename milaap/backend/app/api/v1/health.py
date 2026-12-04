"""``GET /health``: live status of the API, its database and its configured integrations."""

import logging
import time
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text

from app import __version__
from app.core.config import get_settings
from app.db.session import get_engine

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


class DatabaseHealth(BaseModel):
    ok: bool
    latency_ms: float | None
    error: str | None


class LlmHealth(BaseModel):
    provider: str
    model: str | None
    configured: bool
    fallback_model: str


class SmsGatewayHealth(BaseModel):
    configured: bool
    test_page_enabled: bool


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    environment: str
    database: DatabaseHealth
    llm: LlmHealth
    sms_gateway: SmsGatewayHealth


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


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    settings = get_settings()
    database = await _check_database()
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
            ),
            sms_gateway=SmsGatewayHealth(
                configured=settings.sms_gateway_configured,
                test_page_enabled=settings.sms_test_page_enabled,
            ),
        )
    )
