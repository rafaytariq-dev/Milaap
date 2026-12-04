"""Extensible async job-handler registry."""

from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

JobHandler = Callable[[dict[str, Any], AsyncSession], Awaitable[None]]
handlers: dict[str, JobHandler] = {}


def job_handler(type: str) -> Callable[[JobHandler], JobHandler]:
    def register(handler: JobHandler) -> JobHandler:
        if type in handlers:
            raise RuntimeError(f"Job handler already registered: {type}")
        handlers[type] = handler
        return handler

    return register
