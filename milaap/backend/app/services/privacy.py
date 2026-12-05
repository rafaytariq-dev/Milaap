"""Data retention purge job (privacy.purge) for expired records."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent import AgentRun, AgentStep
from app.models.contact import Contact
from app.models.enums import ActorType
from app.models.found_person import FoundPerson
from app.models.message import Message
from app.models.missing_report import CaseStatus, MissingReport
from app.models.private_fact import PrivateFact
from app.services.audit import record_audit
from app.worker.registry import job_handler


async def purge_expired_data(
    session: AsyncSession, *, now: datetime | None = None
) -> dict[str, int]:
    """Scrub personal data from expired reports and found-person records, keeping counts."""
    current = now or datetime.now(UTC)
    counts = {
        "reports_purged": 0,
        "found_persons_purged": 0,
        "messages_purged": 0,
        "facts_deleted": 0,
        "steps_purged": 0,
        "contacts_scrubbed": 0,
    }

    expired_reports = list(
        (
            await session.execute(
                select(MissingReport)
                .where(
                    MissingReport.expires_at.is_not(None),
                    MissingReport.expires_at <= current,
                )
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )

    touched_contacts: set[Any] = set()
    for report in expired_reports:
        had_pii = any(
            [
                report.name is not None,
                bool(report.name_variants),
                report.origin_village is not None,
                report.last_seen_place is not None,
                report.clothing is not None,
                report.marks is not None,
                report.raw_text is not None,
            ]
        )
        report.name = None
        report.name_variants = []
        report.origin_village = None
        report.last_seen_place = None
        report.clothing = None
        report.marks = None
        report.raw_text = None

        msg_res = await session.execute(
            update(Message)
            .where(Message.missing_report_id == report.id, Message.body != "[deleted]")
            .values(body="[deleted]")
        )
        msg_count = int(getattr(msg_res, "rowcount", 0) or 0)
        counts["messages_purged"] += msg_count

        run_ids = list(
            (
                await session.execute(
                    select(AgentRun.id).where(AgentRun.missing_report_id == report.id)
                )
            )
            .scalars()
            .all()
        )
        step_count = 0
        if run_ids:
            step_res = await session.execute(
                update(AgentStep)
                .where(
                    AgentStep.run_id.in_(run_ids),
                    AgentStep.payload != {"purged": True},
                )
                .values(payload={"purged": True})
            )
            step_count = int(getattr(step_res, "rowcount", 0) or 0)
            counts["steps_purged"] += step_count

        if had_pii or msg_count > 0 or step_count > 0:
            counts["reports_purged"] += 1
        touched_contacts.add(report.contact_id)

    for contact_id in touched_contacts:
        contact = await session.get(Contact, contact_id, with_for_update=True)
        if contact is None or contact.phone_enc == "[deleted]":
            continue
        has_open = await session.scalar(
            select(MissingReport.id)
            .where(
                MissingReport.contact_id == contact_id,
                MissingReport.status.not_in((CaseStatus.REUNITED, CaseStatus.CLOSED)),
            )
            .limit(1)
        )
        contact.phone_enc = "[deleted]"
        contact.phone_last4 = "0000"
        if has_open is None:
            contact.phone_hash = f"purged:{contact.id}"
        counts["contacts_scrubbed"] += 1

    expired_persons = list(
        (
            await session.execute(
                select(FoundPerson)
                .where(
                    FoundPerson.expires_at.is_not(None),
                    FoundPerson.expires_at <= current,
                )
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    for person in expired_persons:
        had_pii = any(
            [
                person.name is not None,
                bool(person.name_variants),
                person.stated_village is not None,
                person.clothing is not None,
                person.marks is not None,
                person.notes is not None,
            ]
        )
        person.name = None
        person.name_variants = []
        person.stated_village = None
        person.clothing = None
        person.marks = None
        person.notes = None

        fact_res = await session.execute(
            delete(PrivateFact).where(PrivateFact.found_person_id == person.id)
        )
        fact_count = int(getattr(fact_res, "rowcount", 0) or 0)
        counts["facts_deleted"] += fact_count
        if had_pii or fact_count > 0:
            counts["found_persons_purged"] += 1

    await record_audit(
        session,
        actor_type=ActorType.SYSTEM,
        actor_id=None,
        action="privacy_purged",
        entity="system",
        entity_id=None,
        details=counts,
    )
    await session.flush()
    return counts


@job_handler("privacy.purge")
async def privacy_purge_handler(_payload: dict[str, Any], session: AsyncSession) -> None:
    await purge_expired_data(session)
