import uuid

import pytest
from pydantic import ValidationError

from app.core.errors import AppError
from app.schemas.intake import CaseCreate, InboundTest
from app.services.event_bus import EventBus


async def test_event_bus_publishes_privacy_safe_ids_and_statuses() -> None:
    bus = EventBus()
    async with bus.subscribe() as queue:
        await bus.publish("case.created", case_id=uuid.uuid4(), status="received")
        event = queue.get_nowait()
    assert event.name == "case.created"
    assert set(event.data) == {"case_id", "status"}


def test_case_create_normalizes_phone() -> None:
    body = CaseCreate(phone="0300-1234567", sex="unknown")
    assert body.phone == "+923001234567"


@pytest.mark.parametrize("phone", ["", "0211234567", "+913001234567"])
def test_case_create_rejects_invalid_phone(phone: str) -> None:
    with pytest.raises((ValidationError, AppError)):
        CaseCreate(phone=phone, sex="unknown")


def test_test_phone_accepts_from_alias() -> None:
    body = InboundTest.model_validate({"from": "03001234567", "text": "Ali laapata"})
    assert body.from_ == "+923001234567"
