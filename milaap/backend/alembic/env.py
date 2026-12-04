"""Async Alembic environment.

The URL comes from DATABASE_URL (environment or backend/.env) unless overridden with
``alembic -x url=<connection string> ...``. Both go through the same EngineConfig as the app,
so a Neon connection string can be pasted unchanged. Pooled (-pooler) URLs are refused.
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncEngine

import app.models  # noqa: F401  (registers every table on Base.metadata)
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import create_engine_from_config
from app.db.url import build_engine_config, redact

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _raw_url() -> str:
    override = context.get_x_argument(as_dictionary=True).get("url")
    if override:
        return override
    return get_settings().database_url.get_secret_value()


def _direct_engine_or_exit() -> AsyncEngine:
    raw_url = _raw_url()
    engine_config = build_engine_config(raw_url)
    if engine_config.is_pooled:
        raise SystemExit(
            f"Refusing to run migrations through a pooled connection ({redact(raw_url)}).\n"
            "Use Neon's direct connection string: open Connect in the Neon console, turn "
            "'Connection pooling' off, and copy the URL (its host has no '-pooler')."
        )
    return create_engine_from_config(engine_config)


def run_migrations_offline() -> None:
    engine_config = build_engine_config(_raw_url())
    context.configure(
        url=engine_config.url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def _do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = _direct_engine_or_exit()
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_do_run_migrations)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
