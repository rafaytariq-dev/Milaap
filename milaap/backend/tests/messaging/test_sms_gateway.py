import base64
import hashlib
import hmac
import json
import logging

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.core.errors import AppError
from app.integrations.sms_gateway import (
    DeliveryStatus,
    GatewaySmsSender,
    IncomingSms,
    SendError,
    TestPhoneSender,
    parse_webhook_payload,
    verify_webhook_signature,
)

WEBHOOK_SECRET = "hook-secret"


def settings() -> Settings:
    return Settings(
        app_env="test",
        database_url=SecretStr("postgresql://localhost/milaap"),
        sms_gateway_url="http://phone.test:8080",
        sms_gateway_username="sms",
        sms_gateway_password=SecretStr("secret"),
        _env_file=None,
    )


async def test_gateway_sends_documented_request_with_basic_auth() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        expected = base64.b64encode(b"sms:secret").decode()
        assert request.headers["Authorization"] == f"Basic {expected}"
        assert json.loads(request.content) == {
            "textMessage": {"text": "Salam"},
            "phoneNumbers": ["+923001234567"],
        }
        return httpx.Response(202, json={"id": "gateway-1", "state": "Pending"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    sender = GatewaySmsSender(settings(), client=client)
    result = await sender.send("+923001234567", "Salam")
    assert result.accepted is True
    assert result.gateway_message_id == "gateway-1"
    await client.aclose()


@pytest.mark.parametrize(
    ("status", "retryable"), [(400, False), (401, False), (500, True), (503, True)]
)
async def test_gateway_classifies_http_failures(status: int, retryable: bool) -> None:
    transport = httpx.MockTransport(lambda _request: httpx.Response(status))
    async with httpx.AsyncClient(transport=transport) as client:
        sender = GatewaySmsSender(settings(), client=client)
        with pytest.raises(SendError) as caught:
            await sender.send("+923001234567", "Salam")
    assert caught.value.retryable is retryable


async def test_gateway_timeout_is_retryable() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("late", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(timeout)) as client:
        with pytest.raises(SendError) as caught:
            await GatewaySmsSender(settings(), client=client).send("+923001234567", "Salam")
    assert caught.value.retryable is True


async def test_test_phone_never_needs_gateway_id() -> None:
    result = await TestPhoneSender().send("+923001234567", "Salam")
    assert result.accepted is True
    assert result.gateway_message_id is None


def signature(body: bytes, timestamp: str) -> str:
    return hmac.new(WEBHOOK_SECRET.encode(), body + timestamp.encode(), hashlib.sha256).hexdigest()


def test_webhook_signature_valid() -> None:
    body = b'{"event":"sms:received"}'
    verify_webhook_signature(body, signature(body, "1000"), "1000", "hook-secret", now=1100)


@pytest.mark.parametrize(("sig", "timestamp"), [(None, "1000"), ("bad", "1000"), ("bad", None)])
def test_webhook_signature_missing_or_invalid(sig: str | None, timestamp: str | None) -> None:
    with pytest.raises(AppError) as caught:
        verify_webhook_signature(b"{}", sig, timestamp, "hook-secret", now=1000)
    assert caught.value.status_code == 401


def test_webhook_signature_rejects_stale_timestamp() -> None:
    with pytest.raises(AppError) as caught:
        verify_webhook_signature(b"{}", signature(b"{}", "1000"), "1000", "hook-secret", now=1301)
    assert caught.value.code == "stale_webhook"


def event(event_name: str, **payload: object) -> dict[str, object]:
    return {"id": "evt-1", "event": event_name, "payload": {"messageId": "msg-1", **payload}}


def test_parses_incoming_sms() -> None:
    parsed = parse_webhook_payload(
        event(
            "sms:received",
            phoneNumber="+923001234567",
            message="Ali laapata",
            receivedAt="2026-12-05T12:00:00Z",
        )
    )
    assert isinstance(parsed, IncomingSms)
    assert parsed.message == "Ali laapata"


@pytest.mark.parametrize(
    ("name", "time_field", "status"),
    [
        ("sms:sent", "sentAt", "sent"),
        ("sms:delivered", "deliveredAt", "delivered"),
        ("sms:failed", "failedAt", "failed"),
        ("sms:cancelled", "cancelledAt", "failed"),
    ],
)
def test_parses_documented_status_events(name: str, time_field: str, status: str) -> None:
    parsed = parse_webhook_payload(
        event(name, **{time_field: "2026-12-05T12:00:00Z", "reason": "radio"})
    )
    assert isinstance(parsed, DeliveryStatus)
    assert parsed.status == status


def test_unknown_webhook_is_ignored(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    assert parse_webhook_payload({"id": "evt-x", "event": "system:ping", "payload": {}}) is None
    assert "Ignoring unsupported" in caplog.text
