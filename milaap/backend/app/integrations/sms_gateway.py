"""SMS Gateway for Android local-server integration.

Implemented against the official v1.79.2 documentation and OpenAPI description:
https://github.com/capcom6/android-sms-gateway#local-server
https://capcom6.github.io/android-sms-gateway/swagger.json
https://docs.sms-gate.app/features/webhooks/

Local-server webhooks support HMAC-SHA256 signing. The signature is the hex digest of
``raw_request_body + X-Timestamp`` using the gateway signing key. We therefore verify the
documented ``X-Signature`` and ``X-Timestamp`` headers and reject timestamps more than five
minutes away from the server clock.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

import httpx

from app.core.config import Settings, get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class SendResult:
    gateway_message_id: str | None
    accepted: bool
    error: str | None = None


class SendError(Exception):
    """A gateway failure annotated for the job worker's retry policy."""

    def __init__(self, message: str, *, retryable: bool) -> None:
        super().__init__(message)
        self.retryable = retryable


class SmsSender(Protocol):
    async def send(self, to_e164: str, text: str) -> SendResult: ...


class GatewaySmsSender:
    """Send SMS through the Android app's local HTTP server."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._client = client
        self._owns_client = client is None
        self._auth = httpx.BasicAuth(
            self._settings.sms_gateway_username,
            self._settings.sms_gateway_password.get_secret_value(),
        )

    async def __aenter__(self) -> GatewaySmsSender:
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client and self._client is not None:
            await self._client.aclose()
            self._client = None

    async def send(self, to_e164: str, text: str) -> SendResult:
        client = self._client
        if client is None:
            client = httpx.AsyncClient(timeout=10.0)
            self._client = client

        url = f"{self._settings.sms_gateway_url.rstrip('/')}/message"
        try:
            response = await client.post(
                url,
                json={"textMessage": {"text": text}, "phoneNumbers": [to_e164]},
                auth=self._auth,
                timeout=10.0,
            )
        except httpx.TimeoutException as exc:
            raise SendError("SMS gateway timed out.", retryable=True) from exc
        except httpx.RequestError as exc:
            raise SendError("SMS gateway could not be reached.", retryable=True) from exc

        if 400 <= response.status_code < 500:
            raise SendError(
                f"SMS gateway rejected the request (HTTP {response.status_code}).",
                retryable=False,
            )
        if response.status_code >= 500:
            raise SendError(
                f"SMS gateway failed (HTTP {response.status_code}).",
                retryable=True,
            )
        if response.status_code < 200 or response.status_code >= 300:
            raise SendError(
                f"Unexpected SMS gateway response (HTTP {response.status_code}).",
                retryable=False,
            )

        try:
            payload = response.json()
            message_id = payload["id"]
            if not isinstance(message_id, str) or not message_id:
                raise KeyError("id")
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            raise SendError("SMS gateway response has no message id.", retryable=True) from exc
        return SendResult(gateway_message_id=message_id, accepted=True)


class TestPhoneSender:
    """Labelled local test channel; persistence is handled by the messaging service."""

    async def send(self, to_e164: str, text: str) -> SendResult:
        del to_e164, text
        return SendResult(gateway_message_id=None, accepted=True)


def verify_webhook_signature(
    raw_body: bytes,
    signature: str | None,
    timestamp: str | None,
    secret: str,
    *,
    now: float | None = None,
) -> None:
    """Validate the gateway HMAC and its five-minute replay window."""

    if not signature or not timestamp or not secret:
        raise AppError("invalid_webhook", "Webhook authentication failed.", 401)
    try:
        sent_at = int(timestamp)
    except ValueError as exc:
        raise AppError("invalid_webhook", "Webhook authentication failed.", 401) from exc
    current = time.time() if now is None else now
    if abs(current - sent_at) > 300:
        raise AppError("stale_webhook", "Webhook timestamp is stale.", 401)

    expected = hmac.new(
        secret.encode("utf-8"), raw_body + timestamp.encode("ascii"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected, signature.lower()):
        raise AppError("invalid_webhook", "Webhook authentication failed.", 401)


@dataclass(frozen=True, slots=True)
class IncomingSms:
    event_id: str
    gateway_message_id: str
    phone_number: str
    message: str
    received_at: datetime


@dataclass(frozen=True, slots=True)
class DeliveryStatus:
    event_id: str
    gateway_message_id: str
    status: str
    occurred_at: datetime
    error: str | None = None


WebhookEvent = IncomingSms | DeliveryStatus


def _datetime(value: Any, field: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"Webhook payload field {field!r} must be a timestamp.")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _required_string(mapping: dict[str, Any], field: str) -> str:
    value = mapping.get(field)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Webhook payload field {field!r} must be a non-empty string.")
    return value


def parse_webhook_payload(data: dict[str, Any]) -> WebhookEvent | None:
    """Parse documented SMS events; safely ignore other event types."""

    event = data.get("event")
    if not isinstance(event, str):
        raise ValueError("Webhook event must be a string.")
    if event not in {"sms:received", "sms:sent", "sms:delivered", "sms:failed", "sms:cancelled"}:
        logger.info("Ignoring unsupported SMS gateway webhook", extra={"event": event})
        return None

    event_id = _required_string(data, "id")
    payload = data.get("payload")
    if not isinstance(payload, dict):
        raise ValueError("Webhook payload must be an object.")
    message_id = _required_string(payload, "messageId")

    if event == "sms:received":
        return IncomingSms(
            event_id=event_id,
            gateway_message_id=message_id,
            phone_number=_required_string(payload, "phoneNumber"),
            message=_required_string(payload, "message"),
            received_at=_datetime(payload.get("receivedAt"), "receivedAt"),
        )

    fields = {
        "sms:sent": ("sent", "sentAt"),
        "sms:delivered": ("delivered", "deliveredAt"),
        "sms:failed": ("failed", "failedAt"),
        "sms:cancelled": ("failed", "cancelledAt"),
    }
    status, timestamp_field = fields[event]
    error = payload.get("reason") if event == "sms:failed" else None
    return DeliveryStatus(
        event_id=event_id,
        gateway_message_id=message_id,
        status=status,
        occurred_at=_datetime(payload.get(timestamp_field), timestamp_field),
        error=error if isinstance(error, str) else None,
    )
