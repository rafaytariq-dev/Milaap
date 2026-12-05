"""Reunification handover, cancellation, listing and 24-hour no-show checks."""

import hmac
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import keyed_hash
from app.models.agent import MatchCandidate
from app.models.camp import Camp
from app.models.contact import Contact
from app.models.enums import ActorType, Role
from app.models.found_person import FoundPerson, FoundStatus
from app.models.message import MessagePurpose
from app.models.missing_report import CaseStatus, MissingReport
from app.models.verification import Reunification, ReunificationStatus
from app.schemas.auth import CurrentUser
from app.services import sms_templates
from app.services.audit import record_audit
from app.services.event_bus import event_bus
from app.services.messaging import queue_sms
from app.worker.registry import job_handler

MAX_CODE_ATTEMPTS = 5


async def list_reunifications(
    session: AsyncSession,
    user: CurrentUser,
    *,
    camp_id: uuid.UUID | None = None,
    status_filter: ReunificationStatus | None = None,
) -> list[dict[str, Any]]:
    effective_camp_id = user.camp_id if user.role == Role.VOLUNTEER else camp_id
    stmt = (
        select(Reunification, MatchCandidate, MissingReport, FoundPerson, Camp)
        .join(MatchCandidate, MatchCandidate.id == Reunification.match_candidate_id)
        .join(MissingReport, MissingReport.id == MatchCandidate.missing_report_id)
        .join(FoundPerson, FoundPerson.id == MatchCandidate.found_person_id)
        .join(Camp, Camp.id == Reunification.camp_id)
        .order_by(Reunification.meet_at.asc())
    )
    if effective_camp_id is not None:
        stmt = stmt.where(Reunification.camp_id == effective_camp_id)
    if status_filter is not None:
        stmt = stmt.where(Reunification.status == status_filter)

    rows = (await session.execute(stmt)).all()
    return [
        {
            "id": r.id,
            "match_candidate_id": r.match_candidate_id,
            "case_id": report.id,
            "case_no": report.case_no,
            "case_name": report.name,
            "found_person_id": person.id,
            "found_person_ref_no": person.ref_no,
            "found_person_name": person.name,
            "camp_id": camp.id,
            "camp_name": camp.name,
            "meet_at": r.meet_at,
            "failed_code_attempts": r.failed_code_attempts,
            "status": r.status,
            "completed_at": r.completed_at,
        }
        for r, _cand, report, person, camp in rows
    ]


async def complete_handover(
    session: AsyncSession,
    user: CurrentUser,
    reunification_id: uuid.UUID,
    pickup_code: str,
) -> Reunification:
    reunification = await session.get(Reunification, reunification_id, with_for_update=True)
    if reunification is None:
        raise AppError("reunification_not_found", "Reunification not found.", 404)

    if user.role == Role.VOLUNTEER and user.camp_id != reunification.camp_id:
        raise AppError(
            "forbidden_camp",
            "You can only complete handovers at your assigned camp.",
            403,
        )

    if reunification.status != ReunificationStatus.SCHEDULED:
        raise AppError(
            "reunification_not_scheduled",
            f"Reunification is '{reunification.status.value}', not scheduled.",
            409,
        )

    if reunification.failed_code_attempts >= MAX_CODE_ATTEMPTS:
        raise AppError(
            "reunification_locked",
            "Too many failed pickup code attempts. A coordinator must review this case.",
            409,
        )

    candidate = await session.get(MatchCandidate, reunification.match_candidate_id)
    assert candidate is not None
    report = await session.get(MissingReport, candidate.missing_report_id, with_for_update=True)
    assert report is not None

    submitted_hash = keyed_hash(pickup_code.strip())
    if not hmac.compare_digest(submitted_hash, reunification.pickup_code_hash):
        reunification.failed_code_attempts += 1
        attempts = reunification.failed_code_attempts
        await record_audit(
            session,
            actor_type=ActorType.USER,
            actor_id=user.id,
            action="handover_code_failed",
            entity="reunification",
            entity_id=reunification.id,
            details={"attempts": attempts},
        )
        if attempts >= MAX_CODE_ATTEMPTS:
            report.status = CaseStatus.ESCALATED
            await record_audit(
                session,
                actor_type=ActorType.SYSTEM,
                actor_id=None,
                action="case_escalated",
                entity="case",
                entity_id=report.id,
                details={"reason": "5 failed pickup code attempts at camp desk"},
            )
            await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
        await session.commit()
        remaining = max(0, MAX_CODE_ATTEMPTS - attempts)
        raise AppError(
            "invalid_pickup_code",
            f"Incorrect pickup code. {remaining} attempt(s) remaining.",
            400,
        )

    now = datetime.now(UTC)
    reunification.status = ReunificationStatus.COMPLETED
    reunification.completed_by = user.id
    reunification.completed_at = now

    person = await session.get(FoundPerson, candidate.found_person_id, with_for_update=True)
    assert person is not None
    person.status = FoundStatus.REUNITED
    person.expires_at = now + timedelta(days=get_settings().record_retention_days)

    report.status = CaseStatus.REUNITED
    contact = await session.get(Contact, report.contact_id)
    if contact is not None and not contact.opted_out:
        await queue_sms(
            session,
            contact,
            report,
            sms_templates.reunification_completed(),
            MessagePurpose.CONFIRM,
        )

    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=user.id,
        action="handover_completed",
        entity="reunification",
        entity_id=reunification.id,
        details={"found_person_id": str(person.id), "case_id": str(report.id)},
    )
    await session.commit()
    await event_bus.publish(
        "reunification.completed",
        case_id=report.id,
        reunification_id=str(reunification.id),
    )
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
    return reunification


async def cancel_reunification(
    session: AsyncSession,
    user: CurrentUser,
    reunification_id: uuid.UUID,
    note: str,
) -> Reunification:
    reunification = await session.get(Reunification, reunification_id, with_for_update=True)
    if reunification is None:
        raise AppError("reunification_not_found", "Reunification not found.", 404)
    if reunification.status != ReunificationStatus.SCHEDULED:
        raise AppError(
            "reunification_not_scheduled",
            f"Reunification is '{reunification.status.value}', not scheduled.",
            409,
        )

    candidate = await session.get(MatchCandidate, reunification.match_candidate_id)
    assert candidate is not None
    report = await session.get(MissingReport, candidate.missing_report_id, with_for_update=True)
    assert report is not None

    reunification.status = ReunificationStatus.CANCELLED
    report.status = CaseStatus.ESCALATED
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=user.id,
        action="reunification_cancelled",
        entity="reunification",
        entity_id=reunification.id,
        details={"note": note},
    )
    await session.commit()
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
    return reunification


@job_handler("reunification.check")
async def reunification_check_handler(payload: dict[str, Any], session: AsyncSession) -> None:
    reunification_id = uuid.UUID(str(payload["reunification_id"]))
    reunification = await session.get(Reunification, reunification_id, with_for_update=True)
    if reunification is None or reunification.status != ReunificationStatus.SCHEDULED:
        return

    if datetime.now(UTC) < reunification.meet_at + timedelta(hours=24):
        return

    reunification.status = ReunificationStatus.NO_SHOW
    candidate = await session.get(MatchCandidate, reunification.match_candidate_id)
    if candidate is not None:
        report = await session.get(MissingReport, candidate.missing_report_id, with_for_update=True)
        if report is not None and report.status == CaseStatus.REUNIFICATION_SENT:
            report.status = CaseStatus.ESCALATED
            await record_audit(
                session,
                actor_type=ActorType.SYSTEM,
                actor_id=None,
                action="reunification_no_show",
                entity="reunification",
                entity_id=reunification.id,
                details={"case_id": str(report.id)},
            )
            await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
