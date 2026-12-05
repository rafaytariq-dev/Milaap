"""Markdown run-log exporter for judges and coordinators (privacy-safe)."""

import json
import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.agent import AgentRun, AgentStep, MatchCandidate
from app.models.contact import Contact
from app.models.message import Message, MessageDirection
from app.models.missing_report import MissingReport
from app.models.user import User
from app.models.verification import Approval, Reunification, Verification

_CODE_RE = re.compile(r"(Pickup code:\s*)\d{6}")
_PHONE_RE = re.compile(r"(?:\+?92\s?3\d{2}[\s-]?\d{7}|03\d{2}[\s-]?\d{7})")


def _redact(text: str) -> str:
    masked = _PHONE_RE.sub("[MASKED_PHONE]", text)
    return _CODE_RE.sub(r"\1••••••", masked)


async def export_case_run_log(session: AsyncSession, case_id: uuid.UUID) -> str:
    """Build a complete, privacy-safe Markdown run log for one case."""
    report = await session.get(MissingReport, case_id)
    if report is None:
        raise AppError("case_not_found", "Case not found.", 404)
    contact = await session.get(Contact, report.contact_id)
    masked_phone = f"+92 3•• •••{contact.phone_last4}" if contact else "unknown"

    lines: list[str] = [
        f"# Milaap Run Log — {report.case_no}",
        "",
        f"- **Status:** {report.status.value}",
        f"- **Source:** {report.source.value}",
        f"- **Reporter:** {masked_phone}",
        f"- **Name:** {report.name or 'Unknown'} | **Age:** {report.age_years or 'Unknown'} "
        f"| **Sex:** {report.sex.value}",
        f"- **Origin:** {report.origin_village or '—'}, {report.origin_district or '—'}",
        "",
        "## Agent Runs",
        "",
    ]

    runs = list(
        (
            await session.execute(
                select(AgentRun)
                .where(AgentRun.missing_report_id == report.id)
                .order_by(AgentRun.started_at.asc())
            )
        )
        .scalars()
        .all()
    )
    if not runs:
        lines.append("_No agent runs recorded._\n")

    for idx, run in enumerate(runs, start=1):
        dur = (
            f"{round((run.finished_at - run.started_at).total_seconds() * 1000)} ms"
            if run.finished_at
            else "running"
        )
        lines.extend(
            [
                f"### Run {idx}: {run.agent.value} ({run.status.value})",
                f"- **Trigger:** `{run.trigger}` | **Provider:** {run.provider or '—'} "
                f"| **Model:** {run.model or '—'}",
                f"- **Duration:** {dur} | **Tokens:** {run.tokens_in} in / {run.tokens_out} out",
                "",
            ]
        )
        steps = list(
            (
                await session.execute(
                    select(AgentStep)
                    .where(AgentStep.run_id == run.id)
                    .order_by(AgentStep.seq.asc())
                )
            )
            .scalars()
            .all()
        )
        for step in steps:
            payload_str = _redact(json.dumps(step.payload, ensure_ascii=False))
            lines.append(f"{step.seq}. **[{step.kind.value}] `{step.name}`**: `{payload_str}`")
        lines.append("")

    candidates = list(
        (
            await session.execute(
                select(MatchCandidate)
                .where(MatchCandidate.missing_report_id == report.id)
                .order_by(MatchCandidate.score.desc())
            )
        )
        .scalars()
        .all()
    )
    if candidates:
        lines.extend(["## Verifications & Coordinator Decisions", ""])
        for cand in candidates:
            lines.append(
                f"### Candidate `{cand.id}` "
                f"(score={float(cand.score):.2f}, status={cand.status.value})"
            )
            vers = list(
                (
                    await session.execute(
                        select(Verification)
                        .where(Verification.match_candidate_id == cand.id)
                        .order_by(Verification.asked_at.asc())
                    )
                )
                .scalars()
                .all()
            )
            for v in vers:
                lines.append(
                    f"- Verification `{v.result.value}`: Q={v.question_text!r} "
                    f"| Claim={v.claimed_value!r}"
                )
            approvals = (
                await session.execute(
                    select(Approval, User.full_name)
                    .join(User, User.id == Approval.decided_by)
                    .where(Approval.match_candidate_id == cand.id)
                    .order_by(Approval.created_at.asc())
                )
            ).all()
            for a, uname in approvals:
                lines.append(
                    f"- Decision by **{uname}**: `{a.decision.value}`"
                    + (f" (note: {a.note})" if a.note else "")
                )
            reun = (
                await session.execute(
                    select(Reunification).where(Reunification.match_candidate_id == cand.id)
                )
            ).scalar_one_or_none()
            if reun is not None:
                lines.append(
                    f"- Reunification `{reun.status.value}` scheduled for "
                    f"{reun.meet_at.isoformat()}"
                )
            lines.append("")

    messages = list(
        (
            await session.execute(
                select(Message)
                .where(Message.missing_report_id == report.id)
                .order_by(Message.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    lines.extend(["## SMS Timeline", ""])
    for m in messages:
        who = "MILAAP" if m.direction == MessageDirection.OUT else "FAMILY"
        lines.append(
            f"- [{m.created_at.isoformat()}] **{who}** ({m.purpose.value}, "
            f"{m.status.value}): {_redact(m.body)}"
        )

    return "\n".join(lines) + "\n"
