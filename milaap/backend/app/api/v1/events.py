"""Authenticated server-sent events for live case updates."""

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUserDep
from app.core.config import get_settings
from app.services.event_bus import event_bus
from app.worker.runner import run


@asynccontextmanager
async def worker_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    stop = asyncio.Event()
    task = asyncio.create_task(run(stop)) if get_settings().worker_enabled else None
    try:
        yield
    finally:
        stop.set()
        if task is not None:
            await task


router = APIRouter(tags=["events"], lifespan=worker_lifespan)


@router.get("/events")
async def events(_user: CurrentUserDep, case_id: uuid.UUID | None = None) -> StreamingResponse:
    async def stream() -> AsyncIterator[str]:
        yield "event: ready\ndata: {}\n\n"
        async with event_bus.subscribe() as queue:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15)
                except TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                if case_id and event.data.get("case_id") != str(case_id):
                    continue
                yield f"event: {event.name}\ndata: {json.dumps(event.data)}\n\n"

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )
