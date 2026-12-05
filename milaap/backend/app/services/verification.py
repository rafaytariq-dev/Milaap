"""Deterministic verification grading, rejection cascade and 24-hour expiry."""

import re
import uuid
from datetime import UTC, datetime
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import decrypt_text, keyed_hash
from app.models.agent import MatchCandidate, MatchStatus
from app.models.contact import Contact
from app.models.enums import ActorType
from app.models.message import MessagePurpose
from app.models.missing_report import CaseStatus, MissingReport
from app.models.private_fact import PrivateFact
from app.models.verification import Verification, VerificationResult
from app.services import jobs, names, sms_templates
from app.services.audit import record_audit
from app.services.event_bus import event_bus
from app.services.messaging import queue_sms

_MULTI_GUESS_RE = re.compile(r"(?:,|/|\b(?:or|ya)\b|،)", re.IGNORECASE)


def grade_claim(claim: str, fact: PrivateFact) -> VerificationResult:
    """Deterministically grade a family's claimed answer against a stored private fact.

    The decrypted answer never leaves this function, is never logged, and is cleared before return.
    """
    if _MULTI_GUESS_RE.search(claim):
        return VerificationResult.NO_MATCH
    claim_norm = names.normalize(claim)
    if not claim_norm:
        return VerificationResult.NO_MATCH

    if keyed_hash(claim_norm) == fact.answer_key:
        return VerificationResult.MATCH

    answer = decrypt_text(fact.answer_enc)
    try:
        answer_norm = names.normalize(answer)
        if not answer_norm:
            return VerificationResult.NO_MATCH

        if claim_norm == answer_norm:
            return VerificationResult.MATCH

        claim_groups = [set(g) for g in names.token_variant_groups(claim_norm)]
        answer_groups = [set(g) for g in names.token_variant_groups(answer_norm)]
        if claim_groups and answer_groups:
            matched_c = sum(1 for cg in claim_groups if any(cg & ag for ag in answer_groups))
            matched_a = sum(1 for ag in answer_groups if any(ag & cg for cg in claim_groups))
            if matched_c == len(claim_groups) and matched_a == len(answer_groups):
                return VerificationResult.MATCH
            any_token_match = matched_c > 0 or matched_a > 0
        else:
            any_token_match = False

        claim_roman = names.transliterate_urdu(claim_norm)
        answer_roman = names.transliterate_urdu(answer_norm)
        ratio = max(
            SequenceMatcher(None, claim_norm, answer_norm).ratio(),
            SequenceMatcher(None, claim_roman, answer_roman).ratio(),
        )
        if ratio >= 0.85:
            return VerificationResult.MATCH
        if any_token_match or ratio >= 0.60:
            return VerificationResult.PARTIAL
        return VerificationResult.NO_MATCH
    finally:
        answer = ""
        del answer


async def reject_candidate_and_advance(
    session: AsyncSession,
    candidate: MatchCandidate,
    report: MissingReport,
    *,
    actor_type: ActorType,
    actor_id: uuid.UUID | None,
    reason: str,
) -> CaseStatus:
    """Reject a candidate, send neutral SMS, and advance to the next candidate or watching."""
    candidate.status = MatchStatus.REJECTED

    contact = await session.get(Contact, report.contact_id)
    if contact is not None and not contact.opted_out:
        await queue_sms(
            session,
            contact,
            report,
            sms_templates.neutral_rejection_update(),
            MessagePurpose.CONFIRM,
        )

    threshold = get_settings().match_threshold
    next_candidate = (
        await session.execute(
            select(MatchCandidate)
            .where(
                MatchCandidate.missing_report_id == report.id,
                MatchCandidate.id != candidate.id,
                MatchCandidate.status == MatchStatus.PROPOSED,
                MatchCandidate.score >= threshold,
            )
            .order_by(MatchCandidate.score.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if next_candidate is not None:
        report.status = CaseStatus.CANDIDATE_FOUND
        await jobs.enqueue(
            session,
            "verify.start",
            {"candidate_id": str(next_candidate.id), "trigger": "next_candidate"},
        )
    else:
        report.status = CaseStatus.NO_MATCH_WATCHING

    await record_audit(
        session,
        actor_type=actor_type,
        actor_id=actor_id,
        action="candidate_rejected",
        entity="match_candidate",
        entity_id=candidate.id,
        details={"reason": reason, "next_status": report.status.value},
    )
    await session.flush()
    await event_bus.publish("match.updated", case_id=report.id, status=report.status.value)
    await event_bus.publish("case.updated", case_id=report.id, status=report.status.value)
    return report.status


async def expire_pending_verifications(
    session: AsyncSession, *, now: datetime | None = None
) -> int:
    """Mark overdue pending verifications as expired and escalate their cases."""
    current = now or datetime.now(UTC)
    overdue = list(
        (
            await session.execute(
                select(Verification)
                .where(
                    Verification.result == VerificationResult.PENDING,
                    Verification.expires_at <= current,
                )
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    if not overdue:
        return 0

    escalated_cases: list[uuid.UUID] = []
    for item in overdue:
        item.result = VerificationResult.EXPIRED
        item.graded_at = current
        candidate = await session.get(MatchCandidate, item.match_candidate_id)
        if candidate is None:
            continue
        report = await session.get(MissingReport, candidate.missing_report_id, with_for_update=True)
        if report is not None and report.status == CaseStatus.VERIFYING:
            report.status = CaseStatus.ESCALATED
            escalated_cases.append(report.id)
            await record_audit(
                session,
                actor_type=ActorType.SYSTEM,
                actor_id=None,
                action="case_escalated",
                entity="case",
                entity_id=report.id,
                details={
                    "reason": "No reply to the verification question within 24 hours",
                    "verification_id": str(item.id),
                },
            )

    await session.flush()
    for case_id in escalated_cases:
        await event_bus.publish("case.updated", case_id=case_id, status=CaseStatus.ESCALATED.value)
    return len(overdue)
