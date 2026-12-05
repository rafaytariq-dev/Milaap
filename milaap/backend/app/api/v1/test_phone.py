"""Development-only labelled test SMS channel."""

import secrets
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.agents.llm import ModelReply, ToolCall, load_scripted_replies
from app.api.deps import SessionDep, require_roles
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import enforce_rate_limit
from app.core.security import keyed_hash
from app.models.enums import Role
from app.models.message import MessageChannel
from app.repositories import cases as cases_repo
from app.repositories import messaging as messaging_repo
from app.schemas.auth import CurrentUser
from app.schemas.common import Envelope
from app.schemas.intake import InboundTest, MessageOut
from app.services.messaging import receive_inbound
from app.services.phones import normalize_pk_phone

router = APIRouter(prefix="/test-phone", tags=["test phone"])
Admin = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]


def _enabled() -> None:
    if not get_settings().sms_test_page_enabled:
        raise AppError("not_found", "Test phone is disabled.", 404)


@router.post("/inbound", response_model=Envelope[dict[str, bool]])
async def inbound(
    body: InboundTest, _user: Admin, session: SessionDep
) -> Envelope[dict[str, bool]]:
    _enabled()
    enforce_rate_limit("test_phone:inbound", capacity=30)
    await receive_inbound(
        session, body.from_, body.text, f"test-{secrets.token_urlsafe(16)}", MessageChannel.TEST
    )
    return Envelope(data={"accepted": True})


@router.get("/outbox", response_model=Envelope[list[MessageOut]])
async def outbox(phone: str, _user: Admin, session: SessionDep) -> Envelope[list[MessageOut]]:
    _enabled()
    contact = await cases_repo.contact_by_hash(session, keyed_hash(normalize_pk_phone(phone)))
    if contact is None:
        return Envelope(data=[])
    return Envelope(
        data=[
            MessageOut.model_validate(item)
            for item in await messaging_repo.outbox(session, contact.id)
        ]
    )


class _ScriptedToolCallIn(BaseModel):
    id: str
    name: str
    arguments_json: str


class _ScriptedReplyIn(BaseModel):
    text: str | None = None
    tool_calls: list[_ScriptedToolCallIn] = []
    model: str = "scripted"
    provider: str = "scripted"


class _ScriptedQueueIn(BaseModel):
    replies: list[_ScriptedReplyIn]


@router.post("/scripted-llm", response_model=Envelope[dict[str, int]])
async def set_scripted_llm(body: _ScriptedQueueIn, _user: Admin) -> Envelope[dict[str, int]]:
    """TEST AND DEMO ONLY: load scripted model replies when LLM_PROVIDER=scripted."""
    _enabled()
    if get_settings().llm_provider != "scripted":
        raise AppError("not_found", "Scripted LLM is only available when LLM_PROVIDER=scripted.", 404)
    load_scripted_replies(
        [
            ModelReply(
                text=r.text,
                tool_calls=[
                    ToolCall(id=tc.id, name=tc.name, arguments_json=tc.arguments_json)
                    for tc in r.tool_calls
                ],
                model=r.model,
                provider=r.provider,
            )
            for r in body.replies
        ]
    )
    return Envelope(data={"loaded": len(body.replies)})
