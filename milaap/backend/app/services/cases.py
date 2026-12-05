"""Case rules and privacy-safe response assembly."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import decrypt_text
from app.models.contact import Contact
from app.models.enums import ActorType
from app.models.message import MessagePurpose
from app.models.missing_report import CaseSource, CaseStatus, MissingReport
from app.repositories import cases as repo
from app.schemas.auth import CurrentUser
from app.schemas.common import Page, PageParams
from app.schemas.intake import (
    CaseCreate,
    CaseFilters,
    CaseOut,
    CaseSummary,
    CaseSummaryCounts,
    CaseUpdate,
    MessageOut,
)
from app.services import jobs, names
from app.services.audit import record_audit
from app.services.event_bus import event_bus
from app.services.messaging import get_or_create_contact, queue_sms
from app.services.sms_templates import case_closed


def _masked(contact: Contact) -> str:
    return f"+92 3•• •••{contact.phone_last4}"


def _summary(report: MissingReport, contact: Contact) -> CaseSummary:
    return CaseSummary(
        id=report.id,
        case_no=report.case_no,
        name=report.name,
        age_years=report.age_years,
        origin=report.origin_village or report.origin_district,
        source=report.source,
        status=report.status,
        phone_masked=_masked(contact),
        updated_at=report.updated_at,
    )


async def _detail(session: AsyncSession, report: MissingReport, contact: Contact) -> CaseOut:
    messages = await repo.thread(session, report.id)
    return CaseOut(
        **_summary(report, contact).model_dump(),
        sex=report.sex,
        origin_village=report.origin_village,
        origin_district=report.origin_district,
        last_seen_place=report.last_seen_place,
        last_seen_at=report.last_seen_at,
        clothing=report.clothing,
        marks=report.marks,
        raw_text=report.raw_text,
        opted_out=contact.opted_out,
        closed_reason=report.closed_reason,
        messages=[MessageOut.model_validate(message) for message in messages],
    )


async def list_cases(
    session: AsyncSession, filters: CaseFilters, params: PageParams
) -> Page[CaseSummary]:
    rows, total = await repo.search(
        session,
        statuses=filters.status,
        source=filters.source,
        q=filters.q,
        offset=params.offset,
        limit=params.limit,
    )
    return Page(
        data=[_summary(report, contact) for report, contact in rows], meta=params.meta(total)
    )


async def get_case(session: AsyncSession, case_id: uuid.UUID) -> CaseOut:
    report = await session.get(MissingReport, case_id)
    if report is None:
        raise AppError("not_found", "Case not found.", 404)
    contact = await session.get(Contact, report.contact_id)
    assert contact is not None
    return await _detail(session, report, contact)


async def create_case(session: AsyncSession, actor: CurrentUser, data: CaseCreate) -> CaseOut:
    contact = await get_or_create_contact(session, data.phone)
    report = MissingReport(
        contact_id=contact.id,
        source=CaseSource.DESK,
        status=CaseStatus.SEARCHING,
        name=data.name,
        name_variants=names.name_variants(data.name) if data.name else [],
        age_years=data.age_years,
        sex=data.sex,
        origin_village=data.origin_village,
        origin_district=data.origin_district,
        last_seen_place=data.last_seen_place,
        last_seen_at=data.last_seen_at,
        clothing=data.clothing,
        marks=data.marks,
        raw_text=data.notes,
        created_by=actor.id,
    )
    session.add(report)
    await session.flush()
    await jobs.enqueue(session, "match.run", {"case_id": str(report.id)})
    await queue_sms(
        session,
        contact,
        report,
        f"Milaap: Aap ki report {report.case_no} darj ho gayi hai. "
        "Hum jald rabta karein ge. Madad ke liye 1121.",
        MessagePurpose.ACK,
    )
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=actor.id,
        action="case_created",
        entity="case",
        entity_id=report.id,
        details={"source": "desk"},
    )
    await session.commit()
    await event_bus.publish("case.created", case_id=report.id, status=report.status.value)
    return await _detail(session, report, contact)


async def update_case(
    session: AsyncSession, actor: CurrentUser, case_id: uuid.UUID, data: CaseUpdate
) -> CaseOut:
    report = await session.get(MissingReport, case_id)
    if report is None:
        raise AppError("not_found", "Case not found.", 404)
    changes = data.model_dump(exclude_unset=True)
    staff_edited = set(report.edited_by_staff or [])
    for field, value in changes.items():
        setattr(report, field, value)
        staff_edited.add(field)
    if "name" in changes:
        report.name_variants = names.name_variants(changes["name"]) if changes["name"] else []
    report.edited_by_staff = sorted(staff_edited)
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=actor.id,
        action="case_updated",
        entity="case",
        entity_id=report.id,
        details={"fields": sorted(changes)},
    )
    await session.commit()
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
    contact = await session.get(Contact, report.contact_id)
    assert contact is not None
    return await _detail(session, report, contact)


async def close_case(
    session: AsyncSession, actor: CurrentUser, case_id: uuid.UUID, reason: str
) -> CaseOut:
    report = await session.get(MissingReport, case_id)
    if report is None:
        raise AppError("not_found", "Case not found.", 404)
    if report.status == CaseStatus.CLOSED:
        raise AppError("case_closed", "Case is already closed.", 409)
    contact = await session.get(Contact, report.contact_id)
    assert contact is not None
    report.status = CaseStatus.CLOSED
    report.closed_reason = reason
    report.closed_at = datetime.now(UTC)
    report.expires_at = report.closed_at + timedelta(days=get_settings().record_retention_days)
    await queue_sms(session, contact, report, case_closed(report.case_no), MessagePurpose.CONFIRM)
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=actor.id,
        action="case_closed",
        entity="case",
        entity_id=report.id,
        details={"reason": reason},
    )
    await session.commit()
    await event_bus.publish("case.updated", case_id=report.id, status="closed")
    return await _detail(session, report, contact)


async def send_manual(
    session: AsyncSession, actor: CurrentUser, case_id: uuid.UUID, text: str
) -> MessageOut:
    report = await session.get(MissingReport, case_id)
    if report is None:
        raise AppError("not_found", "Case not found.", 404)
    contact = await session.get(Contact, report.contact_id)
    assert contact is not None
    message = await queue_sms(session, contact, report, text, MessagePurpose.MANUAL, actor.id)
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=actor.id,
        action="message_queued",
        entity="case",
        entity_id=report.id,
        details={},
    )
    await session.commit()
    await event_bus.publish("message.created", case_id=report.id, message_id=message.id)
    return MessageOut.model_validate(message)


async def reveal_phone(session: AsyncSession, actor: CurrentUser, case_id: uuid.UUID) -> str:
    report = await session.get(MissingReport, case_id)
    if report is None:
        raise AppError("not_found", "Case not found.", 404)
    contact = await session.get(Contact, report.contact_id)
    assert contact is not None
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=actor.id,
        action="phone_revealed",
        entity="case",
        entity_id=report.id,
        details={},
    )
    await session.commit()
    return decrypt_text(contact.phone_enc)


async def get_summary(session: AsyncSession) -> CaseSummaryCounts:
    counts, created = await repo.summary(session)
    return CaseSummaryCounts(by_status=counts, created_today=created)
