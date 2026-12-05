"""Authenticated SMS Gateway webhook."""

from fastapi import APIRouter, Header, Request

from app.api.deps import SessionDep
from app.core.config import get_settings
from app.core.rate_limit import enforce_rate_limit
from app.integrations.sms_gateway import (
    DeliveryStatus,
    IncomingSms,
    parse_webhook_payload,
    verify_webhook_signature,
)
from app.models.message import MessageChannel
from app.schemas.common import Envelope
from app.schemas.intake import WebhookAccepted
from app.services.messaging import receive_inbound, update_delivery

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/sms", response_model=Envelope[WebhookAccepted])
async def sms_webhook(
    request: Request,
    session: SessionDep,
    x_signature: str | None = Header(default=None),
    x_timestamp: str | None = Header(default=None),
) -> Envelope[WebhookAccepted]:
    enforce_rate_limit("webhook:sms", capacity=120)
    raw = await request.body()
    verify_webhook_signature(
        raw, x_signature, x_timestamp, get_settings().sms_webhook_secret.get_secret_value()
    )
    parsed = parse_webhook_payload(await request.json())
    if isinstance(parsed, IncomingSms):
        await receive_inbound(
            session,
            parsed.phone_number,
            parsed.message,
            parsed.gateway_message_id,
            MessageChannel.GATEWAY,
        )
    elif isinstance(parsed, DeliveryStatus):
        await update_delivery(session, parsed.gateway_message_id, parsed.status, parsed.error)
    return Envelope(data=WebhookAccepted())
