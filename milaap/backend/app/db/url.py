"""Turn a PostgreSQL URL (as Neon shows it) into what SQLAlchemy + asyncpg need.

Used by both the application engine and Alembic, so a connection string pasted unchanged
from the Neon console works everywhere.
"""

import ssl
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.engine import URL, make_url

_SCHEMES = {"postgres", "postgresql", "postgresql+asyncpg"}
_VERIFYING_SSLMODES = {"require", "verify-ca", "verify-full"}
CONNECT_TIMEOUT_SECONDS = 10


@dataclass(frozen=True)
class EngineConfig:
    url: str
    connect_args: dict[str, Any] = field(default_factory=dict)
    use_null_pool: bool = False
    is_pooled: bool = False


def _parse(raw_url: str) -> URL:
    url = make_url(raw_url.strip())
    if url.drivername not in _SCHEMES:
        raise ValueError(
            f"Unsupported database URL scheme '{url.drivername}'. "
            "Use postgres://, postgresql:// or postgresql+asyncpg://."
        )
    return url


def build_engine_config(raw_url: str) -> EngineConfig:
    url = _parse(raw_url).set(drivername="postgresql+asyncpg")

    query = dict(url.query)
    sslmode = query.pop("sslmode", None)
    query.pop("channel_binding", None)

    host = url.host or ""
    connect_args: dict[str, Any] = {"timeout": CONNECT_TIMEOUT_SECONDS}

    if sslmode in _VERIFYING_SSLMODES or host.endswith(".neon.tech"):
        connect_args["ssl"] = ssl.create_default_context()

    is_pooled = "-pooler" in host
    if is_pooled:
        # Neon's pooler is PgBouncer in transaction mode: prepared statements cannot be cached.
        connect_args["statement_cache_size"] = 0
        query["prepared_statement_cache_size"] = "0"

    url = url.set(query=query)
    return EngineConfig(
        url=url.render_as_string(hide_password=False),
        connect_args=connect_args,
        use_null_pool=is_pooled,
        is_pooled=is_pooled,
    )


def redact(raw_url: str) -> str:
    """Return the URL with its password replaced by ``***``, safe for logs."""
    try:
        url = make_url(raw_url.strip())
    except Exception:
        return "<unparseable database URL>"
    return url.render_as_string(hide_password=True)
