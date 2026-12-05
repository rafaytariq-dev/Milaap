"""Deterministic action executor for approved reunifications."""

import secrets
import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import keyed_hash
from app.models.agent import MatchCandidate, MatchStatus
from app.models.camp import Camp
from app.models.contact import Contact
from app.models.enums import ActorType
from app.models.found_person import FoundPerson
from app.models.message import MessagePurpose
from app.models.missing_report import CaseStatus, MissingReport
from app.models.verification import Approval, ApprovalDecision, Reunification, ReunificationStatus
from app.services import jobs, sms_templates
from app.services.audit import record_audit
from app.services.event_bus import event_bus
from app.services.messaging import queue_sms


def needs_two_approvals(person: FoundPerson) -> bool:
    """Children under 5 require two different coordinators to approve."""
    return person.approx_age is not None and person.approx_age < 5


async def execute_reunification_approval(
    session: AsyncSession,
    candidate_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> Reunification:
    """Execute reunification side effects once a qualifying approval is stored.

    Raises RuntimeError if no qualifying approval exists.
    Idempotent if a Reunification already exists for the candidate.
    """
    candidate = await session.get(MatchCandidate, candidate_id, with_for_update=True)
    if candidate is None:
        raise RuntimeError(f"MatchCandidate {candidate_id} not found")

    person = await session.get(FoundPerson, candidate.found_person_id)
    if person is None:
        raise RuntimeError(f"FoundPerson {candidate.found_person_id} not found")

    approvals = list(
        (
            await session.execute(
                select(Approval)
                .where(
                    Approval.match_candidate_id == candidate.id,
                    Approval.decision == ApprovalDecision.APPROVED,
                )
                .order_by(Approval.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    distinct_approvers = {a.decided_by for a in approvals}
    required = 2 if needs_two_approvals(person) else 1
    if len(distinct_approvers) < required:
        raise RuntimeError(
            f"qualifying_approval_required: need {required} approval(s), "
            f"found {len(distinct_approvers)}"
        )

    existing = (
        await session.execute(
            select(Reunification).where(Reunification.match_candidate_id == candidate.id)
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    # Prevent two different families from scheduling a reunification for the same found person.
    other_reun = (
        await session.execute(
            select(Reunification.id)
            .join(MatchCandidate, MatchCandidate.id == Reunification.match_candidate_id)
            .where(
                MatchCandidate.found_person_id == candidate.found_person_id,
                Reunification.status.in_(
                    [ReunificationStatus.SCHEDULED, ReunificationStatus.COMPLETED]
                ),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if other_reun is not None:
        raise RuntimeError(
            "person_already_reunifying: another reunification is already scheduled "
            "or completed for this person"
        )

    meet_at = approvals[0].meet_at
    if meet_at is None:
        raise RuntimeError("qualifying_approval_required: meet_at is missing on approval")

    report = await session.get(MissingReport, candidate.missing_report_id, with_for_update=True)
    assert report is not None
    camp = await session.get(Camp, person.camp_id)
    assert camp is not None
    contact = await session.get(Contact, report.contact_id)
    assert contact is not None

    code = f"{secrets.randbelow(1_000_000):06d}"
    reunification = Reunification(
        match_candidate_id=candidate.id,
        camp_id=camp.id,
        meet_at=meet_at,
        pickup_code_hash=keyed_hash(code),
        status=ReunificationStatus.SCHEDULED,
    )
    session.add(reunification)
    await session.flush()

    sms_body = sms_templates.reunification_notice(camp.name, meet_at, code)
    if sms_templates.sms_segments(sms_body) > 2:
        sms_body = sms_templates.reunification_notice(camp.name[:24], meet_at, code)

    if not contact.opted_out:
        await queue_sms(
            session,
            contact,
            report,
            sms_body,
            MessagePurpose.REUNIFICATION,
        )

    candidate.status = MatchStatus.APPROVED
    report.status = CaseStatus.REUNIFICATION_SENT

    other_candidates = list(
        (
            await session.execute(
                select(MatchCandidate)
                .where(
                    MatchCandidate.missing_report_id == report.id,
                    MatchCandidate.id != candidate.id,
                    MatchCandidate.status.in_([MatchStatus.PROPOSED, MatchStatus.VERIFYING]),
                )
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    for other in other_candidates:
        other.status = MatchStatus.SUPERSEDED

    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=actor_id,
        action="reunification_scheduled",
        entity="reunification",
        entity_id=reunification.id,
        details={
            "match_candidate_id": str(candidate.id),
            "camp_id": str(camp.id),
            "meet_at": meet_at.isoformat(),
        },
    )
    check_hours = get_settings().reunification_check_hours
    await jobs.enqueue(
        session,
        "reunification.check",
        {"reunification_id": str(reunification.id)},
        run_after=meet_at + timedelta(hours=check_hours),
    )
    await session.flush()
    await event_bus.publish(
        "reunification.scheduled",
        case_id=report.id,
        reunification_id=str(reunification.id),
    )
    await event_bus.publish("match.updated", case_id=report.id, status=report.status.value)
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
    return reunification
