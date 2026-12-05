"""Inbound intake, outbound queueing and messaging job handlers."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import decrypt_text, encrypt_text, keyed_hash
from app.integrations.sms_gateway import GatewaySmsSender, TestPhoneSender
from app.models.agent import MatchCandidate
from app.models.contact import Contact
from app.models.message import (
    Message,
    MessageChannel,
    MessageDirection,
    MessagePurpose,
    MessageStatus,
)
from app.models.missing_report import CaseSource, CaseStatus, MissingReport
from app.models.verification import Verification, VerificationResult
from app.repositories import cases as cases_repo
from app.repositories import messaging as repo
from app.services import jobs
from app.services.event_bus import event_bus
from app.services.phones import normalize_pk_phone
from app.services.sms_templates import acknowledgement, opted_out_confirmation
from app.worker.registry import job_handler


async def get_or_create_contact(session: AsyncSession, phone: str) -> Contact:
    e164 = normalize_pk_phone(phone)
    digest = keyed_hash(e164)
    contact = await cases_repo.contact_by_hash(session, digest)
    now = datetime.now(UTC)
    if contact is None:
        contact = Contact(
            phone_hash=digest,
            phone_enc=encrypt_text(e164),
            phone_last4=e164[-4:],
            last_seen_at=now,
        )
        session.add(contact)
        await session.flush()
    else:
        contact.last_seen_at = now
    return contact


async def queue_sms(
    session: AsyncSession,
    contact: Contact,
    report: MissingReport | None,
    body: str,
    purpose: MessagePurpose,
    sent_by: uuid.UUID | None = None,
    *,
    allow_opted_out: bool = False,
) -> Message:
    if contact.opted_out and not allow_opted_out:
        raise AppError("contact_opted_out", "This contact has opted out of SMS.", 409)
    channel = MessageChannel.TEST if get_settings().sms_sender == "test" else MessageChannel.GATEWAY
    message = Message(
        direction=MessageDirection.OUT,
        contact_id=contact.id,
        missing_report_id=report.id if report else None,
        body=body,
        purpose=purpose,
        status=MessageStatus.QUEUED,
        channel=channel,
        sent_by_user_id=sent_by,
    )
    session.add(message)
    await session.flush()
    await jobs.enqueue(session, "sms.send", {"message_id": str(message.id)})
    return message


async def receive_inbound(
    session: AsyncSession,
    phone: str,
    text: str,
    gateway_message_id: str,
    channel: MessageChannel,
) -> MissingReport | None:
    if await repo.by_gateway_id(session, gateway_message_id):
        return None
    contact = await get_or_create_contact(session, phone)
    report = await cases_repo.open_case(session, contact.id)
    command = text.strip().upper()
    if command in {"STOP", "BAND"}:
        contact.opted_out = True
        inbound = Message(
            direction=MessageDirection.IN,
            contact_id=contact.id,
            missing_report_id=report.id if report else None,
            body=text,
            purpose=MessagePurpose.CONFIRM,
            status=MessageStatus.RECEIVED,
            channel=channel,
            gateway_message_id=gateway_message_id,
        )
        session.add(inbound)
        await queue_sms(
            session,
            contact,
            report,
            opted_out_confirmation(),
            MessagePurpose.CONFIRM,
            allow_opted_out=True,
        )
        await session.commit()
        await event_bus.publish(
            "message.created", case_id=report.id if report else None, message_id=inbound.id
        )
        return report

    inbound = Message(
        direction=MessageDirection.IN,
        contact_id=contact.id,
        missing_report_id=report.id if report else None,
        body=text,
        purpose=MessagePurpose.INTAKE,
        status=MessageStatus.RECEIVED,
        channel=channel,
        gateway_message_id=gateway_message_id,
    )
    session.add(inbound)
    created = report is None
    if report is None:
        report = MissingReport(
            contact_id=contact.id,
            source=CaseSource.SMS,
            status=CaseStatus.RECEIVED,
            raw_text=text,
        )
        session.add(report)
        await session.flush()
        inbound.missing_report_id = report.id
        await jobs.enqueue(session, "case.acknowledge", {"case_id": str(report.id)})
    else:
        report.updated_at = datetime.now(UTC)
    if report.status in {CaseStatus.RECEIVED, CaseStatus.NEEDS_INFO}:
        now = datetime.now(UTC)
        debounce = get_settings().intake_debounce_seconds
        await jobs.enqueue(
            session,
            "intake.process",
            {
                "case_id": str(report.id),
                "trigger": f"sms:{inbound.id}",
                "enqueued_at": now.isoformat(),
            },
            run_after=now + timedelta(seconds=debounce),
        )
    elif report.status == CaseStatus.VERIFYING:
        pending = (
            await session.execute(
                select(Verification)
                .join(MatchCandidate, MatchCandidate.id == Verification.match_candidate_id)
                .where(
                    MatchCandidate.missing_report_id == report.id,
                    Verification.result == VerificationResult.PENDING,
                )
                .order_by(Verification.asked_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if pending is not None and pending.reply_message_id is None:
            pending.reply_message_id = inbound.id
        now = datetime.now(UTC)
        debounce = get_settings().intake_debounce_seconds
        await jobs.enqueue(
            session,
            "verify.process_reply",
            {
                "case_id": str(report.id),
                "trigger": f"sms:{inbound.id}",
                "enqueued_at": now.isoformat(),
            },
            run_after=now + timedelta(seconds=debounce),
        )
    await session.commit()
    if created:
        await event_bus.publish("case.created", case_id=report.id, status=report.status.value)
    await event_bus.publish("message.created", case_id=report.id, message_id=inbound.id)
    return report


async def update_delivery(
    session: AsyncSession,
    gateway_message_id: str,
    status: str,
    error: str | None = None,
) -> None:
    message = await repo.by_gateway_id(session, gateway_message_id)
    if message is None:
        return
    message.status = MessageStatus(status if status != "cancelled" else "failed")
    message.error = error
    await session.commit()
    await event_bus.publish(
        "message.status",
        case_id=message.missing_report_id,
        message_id=message.id,
        status=message.status.value,
    )


@job_handler("case.acknowledge")
async def acknowledge_handler(payload: dict[str, object], session: AsyncSession) -> None:
    report = await session.get(MissingReport, uuid.UUID(str(payload["case_id"])))
    if report is None:
        return
    contact = await session.get(Contact, report.contact_id)
    if contact is not None:
        await queue_sms(
            session, contact, report, acknowledgement(report.case_no), MessagePurpose.ACK
        )


@job_handler("sms.send")
async def send_handler(payload: dict[str, object], session: AsyncSession) -> None:
    message = await session.get(Message, uuid.UUID(str(payload["message_id"])))
    if message is None or message.status in {MessageStatus.SENT, MessageStatus.DELIVERED}:
        return
    contact = await session.get(Contact, message.contact_id)
    if contact is None:
        raise RuntimeError("Contact missing for outbound message")
    settings = get_settings()
    sender = TestPhoneSender() if settings.sms_sender == "test" else GatewaySmsSender(settings)
    try:
        result = await sender.send(decrypt_text(contact.phone_enc), message.body)
    except Exception as exc:
        message.status = MessageStatus.FAILED
        message.error = str(exc)
        raise
    finally:
        if isinstance(sender, GatewaySmsSender):
            await sender.aclose()
    message.gateway_message_id = result.gateway_message_id
    message.status = MessageStatus.SENT
    message.error = result.error
    await event_bus.publish(
        "message.status",
        case_id=message.missing_report_id,
        message_id=message.id,
        status=message.status.value,
    )
