"""Coordinator approval queue, match card assembly, and decision handling."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.agent import AgentRun, MatchCandidate, MatchStatus
from app.models.camp import Camp
from app.models.contact import Contact
from app.models.enums import ActorType
from app.models.found_person import FoundPerson
from app.models.message import Message
from app.models.missing_report import CaseStatus, MissingReport
from app.models.private_fact import PrivateFact
from app.models.user import User
from app.models.verification import (
    Approval,
    ApprovalDecision,
    Reunification,
    ReunificationStatus,
    Verification,
    VerificationResult,
)
from app.schemas.auth import CurrentUser
from app.schemas.verification import (
    ApprovalQueueItemOut,
    ApprovalRecordOut,
    MatchCardCaseOut,
    MatchCardOut,
    MatchCardPersonOut,
    MatchCardRunOut,
    MatchDecisionIn,
    MatchDecisionOut,
    ReunificationSummaryOut,
    VerificationTimelineItemOut,
)
from app.services import jobs
from app.services.actions import execute_reunification_approval, needs_two_approvals
from app.services.audit import record_audit
from app.services.event_bus import event_bus
from app.services.verification import reject_candidate_and_advance


async def _verifications_for_candidates(
    session: AsyncSession, candidate_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[VerificationTimelineItemOut]]:
    if not candidate_ids:
        return {}
    rows = (
        await session.execute(
            select(Verification, PrivateFact.topic, Message.body)
            .join(PrivateFact, PrivateFact.id == Verification.private_fact_id)
            .outerjoin(Message, Message.id == Verification.reply_message_id)
            .where(Verification.match_candidate_id.in_(candidate_ids))
            .order_by(Verification.asked_at.asc())
        )
    ).all()
    grouped: dict[uuid.UUID, list[VerificationTimelineItemOut]] = {cid: [] for cid in candidate_ids}
    for v, topic, reply_body in rows:
        grouped[v.match_candidate_id].append(
            VerificationTimelineItemOut(
                id=v.id,
                match_candidate_id=v.match_candidate_id,
                private_fact_id=v.private_fact_id,
                topic=topic,
                question_text=v.question_text,
                reply_text=reply_body,
                claimed_value=v.claimed_value,
                result=v.result,
                asked_at=v.asked_at,
                graded_at=v.graded_at,
                expires_at=v.expires_at,
            )
        )
    return grouped


async def list_case_verifications(
    session: AsyncSession, case_id: uuid.UUID
) -> list[VerificationTimelineItemOut]:
    candidate_ids = list(
        (
            await session.execute(
                select(MatchCandidate.id).where(MatchCandidate.missing_report_id == case_id)
            )
        )
        .scalars()
        .all()
    )
    if not candidate_ids:
        return []
    grouped = await _verifications_for_candidates(session, candidate_ids)
    items = [item for sub in grouped.values() for item in sub]
    items.sort(key=lambda item: item.asked_at)
    return items


async def list_approvals(session: AsyncSession) -> list[ApprovalQueueItemOut]:
    rows = (
        await session.execute(
            select(MatchCandidate, MissingReport, FoundPerson, Camp)
            .join(MissingReport, MissingReport.id == MatchCandidate.missing_report_id)
            .join(FoundPerson, FoundPerson.id == MatchCandidate.found_person_id)
            .join(Camp, Camp.id == FoundPerson.camp_id)
            .where(MatchCandidate.status == MatchStatus.VERIFIED)
            .order_by(MatchCandidate.updated_at.asc())
        )
    ).all()
    if not rows:
        return []

    candidate_ids = [cand.id for cand, _, _, _ in rows]
    ver_map = await _verifications_for_candidates(session, candidate_ids)

    approval_rows = (
        await session.execute(
            select(Approval).where(
                Approval.match_candidate_id.in_(candidate_ids),
                Approval.decision == ApprovalDecision.APPROVED,
            )
        )
    ).scalars().all()
    approvals_by_cand: dict[uuid.UUID, set[uuid.UUID]] = {}
    for a in approval_rows:
        approvals_by_cand.setdefault(a.match_candidate_id, set()).add(a.decided_by)

    items: list[ApprovalQueueItemOut] = []
    for cand, report, person, camp in rows:
        vers = ver_map.get(cand.id, [])
        match_v = next((v for v in reversed(vers) if v.result == VerificationResult.MATCH), None)
        latest_v = match_v or (vers[-1] if vers else None)
        summary = (
            f"{latest_v.topic}: claimed '{latest_v.claimed_value}'"
            if latest_v and latest_v.claimed_value
            else (latest_v.topic if latest_v else None)
        )
        items.append(
            ApprovalQueueItemOut(
                id=cand.id,
                case_id=report.id,
                case_no=report.case_no,
                reported_name=report.name,
                reported_age=report.age_years,
                found_person_id=person.id,
                found_person_ref_no=person.ref_no,
                found_person_name=person.name,
                camp_id=camp.id,
                camp_name=camp.name,
                score=float(cand.score),
                verification_grade=latest_v.result if latest_v else None,
                verification_summary=summary,
                needs_second_approval=needs_two_approvals(person),
                approvals_count=len(approvals_by_cand.get(cand.id, set())),
                waiting_since=cand.updated_at,
            )
        )
    return items


async def get_match_card(session: AsyncSession, candidate_id: uuid.UUID) -> MatchCardOut:
    row = (
        await session.execute(
            select(MatchCandidate, MissingReport, Contact, FoundPerson, Camp)
            .join(MissingReport, MissingReport.id == MatchCandidate.missing_report_id)
            .join(Contact, Contact.id == MissingReport.contact_id)
            .join(FoundPerson, FoundPerson.id == MatchCandidate.found_person_id)
            .join(Camp, Camp.id == FoundPerson.camp_id)
            .where(MatchCandidate.id == candidate_id)
        )
    ).first()
    if row is None:
        raise AppError("match_not_found", "Match candidate not found.", 404)

    cand, report, contact, person, camp = row
    vers = (await _verifications_for_candidates(session, [cand.id])).get(cand.id, [])
    used_fact_ids = {v.private_fact_id for v in vers}
    all_fact_ids = set(
        (
            await session.execute(
                select(PrivateFact.id).where(PrivateFact.found_person_id == person.id)
            )
        )
        .scalars()
        .all()
    )
    remaining_facts_count = len(all_fact_ids - used_fact_ids)

    approval_rows = (
        await session.execute(
            select(Approval, User.full_name)
            .join(User, User.id == Approval.decided_by)
            .where(Approval.match_candidate_id == cand.id)
            .order_by(Approval.created_at.asc())
        )
    ).all()
    approvals = [
        ApprovalRecordOut(
            id=a.id,
            decided_by=a.decided_by,
            decided_by_name=uname,
            decision=a.decision,
            note=a.note,
            meet_at=a.meet_at,
            created_at=a.created_at,
        )
        for a, uname in approval_rows
    ]

    run_rows = (
        await session.execute(
            select(AgentRun)
            .where(AgentRun.missing_report_id == report.id)
            .order_by(AgentRun.started_at.desc())
        )
    ).scalars().all()
    runs = [
        MatchCardRunOut(
            id=r.id,
            agent=r.agent,
            trigger=r.trigger,
            status=r.status,
            started_at=r.started_at,
            finished_at=r.finished_at,
        )
        for r in run_rows
    ]

    reun = (
        await session.execute(
            select(Reunification).where(Reunification.match_candidate_id == cand.id)
        )
    ).scalar_one_or_none()
    reun_out = (
        ReunificationSummaryOut(
            id=reun.id,
            match_candidate_id=reun.match_candidate_id,
            case_id=report.id,
            case_no=report.case_no,
            case_name=report.name,
            found_person_id=person.id,
            found_person_ref_no=person.ref_no,
            found_person_name=person.name,
            camp_id=camp.id,
            camp_name=camp.name,
            meet_at=reun.meet_at,
            failed_code_attempts=reun.failed_code_attempts,
            status=reun.status,
            completed_at=reun.completed_at,
        )
        if reun is not None
        else None
    )

    return MatchCardOut(
        id=cand.id,
        status=cand.status,
        score=float(cand.score),
        factors=cand.factors,
        case=MatchCardCaseOut(
            id=report.id,
            case_no=report.case_no,
            status=report.status,
            source=report.source,
            name=report.name,
            age_years=report.age_years,
            sex=report.sex,
            origin_village=report.origin_village,
            origin_district=report.origin_district,
            last_seen_place=report.last_seen_place,
            clothing=report.clothing,
            marks=report.marks,
            phone_masked=f"+92 3•• •••{contact.phone_last4}",
        ),
        found_person=MatchCardPersonOut(
            id=person.id,
            ref_no=person.ref_no,
            name=person.name,
            approx_age=person.approx_age,
            age_is_estimate=person.age_is_estimate,
            sex=person.sex,
            camp_id=camp.id,
            camp_name=camp.name,
            stated_village=person.stated_village,
            stated_district=person.stated_district,
            clothing=person.clothing,
            marks=person.marks,
            status=person.status,
        ),
        verifications=vers,
        remaining_facts_count=remaining_facts_count,
        needs_second_approval=needs_two_approvals(person),
        approvals=approvals,
        runs=runs,
        reunification=reun_out,
    )


async def decide_match(
    session: AsyncSession,
    user: CurrentUser,
    candidate_id: uuid.UUID,
    payload: MatchDecisionIn,
) -> MatchDecisionOut:
    candidate = await session.get(MatchCandidate, candidate_id, with_for_update=True)
    if candidate is None:
        raise AppError("match_not_found", "Match candidate not found.", 404)
    if candidate.status != MatchStatus.VERIFIED:
        raise AppError(
            "not_awaiting_approval",
            f"Candidate is '{candidate.status.value}', not awaiting approval.",
            409,
        )

    report = await session.get(MissingReport, candidate.missing_report_id, with_for_update=True)
    person = await session.get(FoundPerson, candidate.found_person_id)
    assert report is not None
    assert person is not None

    existing_own = (
        await session.execute(
            select(Approval).where(
                Approval.match_candidate_id == candidate.id,
                Approval.decided_by == user.id,
            )
        )
    ).scalar_one_or_none()

    if payload.decision == ApprovalDecision.APPROVED:
        active_for_person = await session.scalar(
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
        if active_for_person is not None:
            raise AppError(
                "person_already_reunifying",
                "Another reunification is already scheduled or completed for this found person.",
                409,
            )
        if payload.meet_at is None:
            raise AppError("meet_at_required", "A meet date and time is required to approve.", 422)
        meet_at = payload.meet_at
        if meet_at.tzinfo is None:
            meet_at = meet_at.replace(tzinfo=UTC)
        now = datetime.now(UTC)
        if meet_at <= now or meet_at > now + timedelta(days=7):
            raise AppError(
                "invalid_meet_at",
                "Meet time must be in the future and within 7 days.",
                422,
            )
        if existing_own is not None and existing_own.decision == ApprovalDecision.APPROVED:
            raise AppError(
                "second_approval_required_by_other",
                "A second, different coordinator must approve reunification for a child under 5.",
                409,
            )
        if existing_own is not None:
            existing_own.decision = ApprovalDecision.APPROVED
            existing_own.note = payload.note
            existing_own.meet_at = meet_at
        else:
            session.add(
                Approval(
                    match_candidate_id=candidate.id,
                    decided_by=user.id,
                    decision=ApprovalDecision.APPROVED,
                    note=payload.note,
                    meet_at=meet_at,
                )
            )
        await session.flush()

        approved_count = len(
            (
                await session.execute(
                    select(Approval.decided_by).where(
                        Approval.match_candidate_id == candidate.id,
                        Approval.decision == ApprovalDecision.APPROVED,
                    )
                )
            )
            .scalars()
            .all()
        )
        if needs_two_approvals(person) and approved_count < 2:
            await record_audit(
                session,
                actor_type=ActorType.USER,
                actor_id=user.id,
                action="first_approval_recorded",
                entity="match_candidate",
                entity_id=candidate.id,
                details={"approvals_count": approved_count, "meet_at": meet_at.isoformat()},
            )
            await session.commit()
            await event_bus.publish(
                "match.updated", case_id=report.id, status=report.status.value
            )
            return MatchDecisionOut(
                candidate_id=candidate.id,
                candidate_status=candidate.status,
                case_status=report.status,
                awaiting_second_approval=True,
                approvals_count=approved_count,
                reunification_id=None,
            )

        reunification = await execute_reunification_approval(session, candidate.id, user.id)
        await session.commit()
        return MatchDecisionOut(
            candidate_id=candidate.id,
            candidate_status=candidate.status,
            case_status=report.status,
            awaiting_second_approval=False,
            approvals_count=approved_count,
            reunification_id=reunification.id,
        )

    note = (payload.note or "").strip()
    if not note:
        raise AppError("note_required", "A note is required for this decision.", 422)

    if payload.decision == ApprovalDecision.MORE_INFO:
        used_ids = set(
            (
                await session.execute(
                    select(Verification.private_fact_id).where(
                        Verification.match_candidate_id == candidate.id
                    )
                )
            )
            .scalars()
            .all()
        )
        all_ids = set(
            (
                await session.execute(
                    select(PrivateFact.id).where(PrivateFact.found_person_id == person.id)
                )
            )
            .scalars()
            .all()
        )
        if not (all_ids - used_ids):
            raise AppError(
                "no_facts_left",
                "No unused private facts remain for this person. Approve, reject, or add a fact.",
                409,
            )

    if existing_own is not None:
        existing_own.decision = payload.decision
        existing_own.note = note
        existing_own.meet_at = None
    else:
        session.add(
            Approval(
                match_candidate_id=candidate.id,
                decided_by=user.id,
                decision=payload.decision,
                note=note,
            )
        )

    if payload.decision == ApprovalDecision.REJECTED:
        await reject_candidate_and_advance(
            session,
            candidate,
            report,
            actor_type=ActorType.USER,
            actor_id=user.id,
            reason=note,
        )
        await session.commit()
        return MatchDecisionOut(
            candidate_id=candidate.id,
            candidate_status=candidate.status,
            case_status=report.status,
            awaiting_second_approval=False,
            approvals_count=0,
        )

    # MORE_INFO: send another verification question
    candidate.status = MatchStatus.VERIFYING
    report.status = CaseStatus.VERIFYING
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=user.id,
        action="more_info_requested",
        entity="match_candidate",
        entity_id=candidate.id,
        details={"note": note},
    )
    await jobs.enqueue(
        session,
        "verify.start",
        {"candidate_id": str(candidate.id), "trigger": f"coordinator:{user.id}"},
    )
    await session.commit()
    await event_bus.publish("match.updated", case_id=report.id, status=report.status.value)
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
    return MatchDecisionOut(
        candidate_id=candidate.id,
        candidate_status=candidate.status,
        case_status=report.status,
        awaiting_second_approval=False,
        approvals_count=0,
    )
