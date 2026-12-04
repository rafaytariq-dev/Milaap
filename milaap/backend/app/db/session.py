"""Lazily created async engine and session factory."""

from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.db.url import EngineConfig, build_engine_config

_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def create_engine_from_config(config: EngineConfig) -> AsyncEngine:
    options: dict[str, Any] = {
        "connect_args": config.connect_args,
        "pool_pre_ping": True,
        # Neon suspends idle computes; never reuse a connection across a suspend.
        "pool_recycle": 300,
    }
    if config.use_null_pool:
        options["poolclass"] = NullPool
    return create_async_engine(config.url, **options)


def get_engine() -> AsyncEngine:
    global _engine, _sessionmaker
    if _engine is None:
        raw_url = get_settings().database_url.get_secret_value()
        _engine = create_engine_from_config(build_engine_config(raw_url))
        _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    get_engine()
    assert _sessionmaker is not None
    return _sessionmaker


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding one session per request."""
    async with get_sessionmaker()() as session:
        yield session


async def dispose_engine() -> None:
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _sessionmaker = None
