"""System state invariant checks used in integration tests and test-only verification."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent import MatchCandidate, MatchStatus
from app.models.audit import AuditLog
from app.models.contact import Contact
from app.models.found_person import FoundPerson, FoundStatus
from app.models.message import Message, MessageDirection, MessagePurpose, MessageStatus
from app.models.missing_report import CaseStatus, MissingReport
from app.models.verification import (
    Approval,
    ApprovalDecision,
    Reunification,
    ReunificationStatus,
    Verification,
    VerificationResult,
)
from app.services.actions import needs_two_approvals


async def check_invariants(session: AsyncSession) -> list[str]:
    """Return a list of invariant violation descriptions (empty when all invariants hold)."""
    violations: list[str] = []

    # 1. No case in awaiting_approval without a verified candidate.
    awaiting_cases = list(
        (
            await session.execute(
                select(MissingReport).where(MissingReport.status == CaseStatus.AWAITING_APPROVAL)
            )
        )
        .scalars()
        .all()
    )
    for report in awaiting_cases:
        verified = await session.scalar(
            select(MatchCandidate.id)
            .where(
                MatchCandidate.missing_report_id == report.id,
                MatchCandidate.status == MatchStatus.VERIFIED,
            )
            .limit(1)
        )
        if verified is None:
            violations.append(
                f"Case {report.case_no} is awaiting_approval without a verified candidate."
            )

    # 2. No reunification without a qualifying approval.
    reuns = list((await session.execute(select(Reunification))).scalars().all())
    for reun in reuns:
        cand = await session.get(MatchCandidate, reun.match_candidate_id)
        if cand is None:
            violations.append(f"Reunification {reun.id} has no match candidate.")
            continue
        person = await session.get(FoundPerson, cand.found_person_id)
        required = 2 if (person is not None and needs_two_approvals(person)) else 1
        approvers = set(
            (
                await session.execute(
                    select(Approval.decided_by).where(
                        Approval.match_candidate_id == cand.id,
                        Approval.decision == ApprovalDecision.APPROVED,
                    )
                )
            )
            .scalars()
            .all()
        )
        if len(approvers) < required:
            violations.append(
                f"Reunification {reun.id} lacks qualifying approval ({len(approvers)}/{required})."
            )

    # 3. At most one active (pending) verification per case.
    active_counts = (
        await session.execute(
            select(MatchCandidate.missing_report_id, func.count(Verification.id))
            .join(MatchCandidate, MatchCandidate.id == Verification.match_candidate_id)
            .where(Verification.result == VerificationResult.PENDING)
            .group_by(MatchCandidate.missing_report_id)
            .having(func.count(Verification.id) > 1)
        )
    ).all()
    for case_id, cnt in active_counts:
        violations.append(f"Case {case_id} has {cnt} active pending verifications.")

    # 4. At most one reunification per match.
    dup_reuns = (
        await session.execute(
            select(Reunification.match_candidate_id, func.count(Reunification.id))
            .group_by(Reunification.match_candidate_id)
            .having(func.count(Reunification.id) > 1)
        )
    ).all()
    for cand_id, cnt in dup_reuns:
        violations.append(f"MatchCandidate {cand_id} has {cnt} reunifications.")

    # 5. No found person reunited without a completed reunification or a manual status note.
    reunited_persons = list(
        (
            await session.execute(
                select(FoundPerson).where(FoundPerson.status == FoundStatus.REUNITED)
            )
        )
        .scalars()
        .all()
    )
    for person in reunited_persons:
        completed_reun = await session.scalar(
            select(Reunification.id)
            .join(MatchCandidate, MatchCandidate.id == Reunification.match_candidate_id)
            .where(
                MatchCandidate.found_person_id == person.id,
                Reunification.status == ReunificationStatus.COMPLETED,
            )
            .limit(1)
        )
        if completed_reun is None:
            manual_audit = await session.scalar(
                select(AuditLog.id)
                .where(
                    AuditLog.entity == "found_person",
                    AuditLog.entity_id == person.id,
                    AuditLog.action.in_(["found_person_status_changed", "status_changed"]),
                )
                .limit(1)
            )
            if manual_audit is None:
                violations.append(
                    f"FoundPerson {person.ref_no} is reunited without completed reunification "
                    "or manual note."
                )

    # 6. No queued SMS to an opted-out contact (except opt-out confirmation).
    bad_queued = (
        await session.execute(
            select(Message.id)
            .join(Contact, Contact.id == Message.contact_id)
            .where(
                Contact.opted_out.is_(True),
                Message.direction == MessageDirection.OUT,
                Message.status == MessageStatus.QUEUED,
                Message.purpose != MessagePurpose.CONFIRM,
            )
        )
    ).all()
    if bad_queued:
        violations.append(f"Found {len(bad_queued)} queued SMS to opted-out contact(s).")

    return violations


async def assert_invariants(session: AsyncSession) -> None:
    violations = await check_invariants(session)
    if violations:
        raise AssertionError("Invariant violations:\n" + "\n".join(violations))
