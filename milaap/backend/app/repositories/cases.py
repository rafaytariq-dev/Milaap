"""Case, contact and thread queries."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.contact import Contact
from app.models.message import Message
from app.models.missing_report import CaseSource, CaseStatus, MissingReport


async def contact_by_hash(session: AsyncSession, phone_hash: str) -> Contact | None:
    return await session.scalar(select(Contact).where(Contact.phone_hash == phone_hash))


async def open_case(session: AsyncSession, contact_id: uuid.UUID) -> MissingReport | None:
    return await session.scalar(
        select(MissingReport)
        .where(
            MissingReport.contact_id == contact_id,
            MissingReport.status.not_in((CaseStatus.REUNITED, CaseStatus.CLOSED)),
        )
        .order_by(MissingReport.updated_at.desc())
        .limit(1)
    )


async def thread(session: AsyncSession, case_id: uuid.UUID) -> list[Message]:
    return list(
        (
            await session.scalars(
                select(Message)
                .where(Message.missing_report_id == case_id)
                .order_by(Message.created_at, Message.id)
            )
        ).all()
    )


async def search(
    session: AsyncSession,
    *,
    statuses: list[CaseStatus],
    source: CaseSource | None,
    q: str | None,
    offset: int,
    limit: int,
) -> tuple[list[tuple[MissingReport, Contact]], int]:
    conditions: list[ColumnElement[bool]] = []
    if statuses:
        conditions.append(MissingReport.status.in_(statuses))
    if source:
        conditions.append(MissingReport.source == source)
    if q:
        conditions.append(
            or_(
                MissingReport.case_no == q.upper(),
                MissingReport.name.op("%")(q),
                MissingReport.raw_text.ilike(f"%{q}%"),
            )
        )
    base = select(MissingReport, Contact).join(Contact).where(*conditions)
    total = int(await session.scalar(select(func.count()).select_from(base.subquery())) or 0)
    rows = (
        await session.execute(
            base.order_by(MissingReport.updated_at.desc()).offset(offset).limit(limit)
        )
    ).all()
    return [(row[0], row[1]) for row in rows], total


async def summary(session: AsyncSession) -> tuple[dict[str, int], int]:
    rows = (
        await session.execute(
            select(MissingReport.status, func.count()).group_by(MissingReport.status)
        )
    ).all()
    today = datetime.now(UTC).date()
    created = int(
        await session.scalar(
            select(func.count())
            .select_from(MissingReport)
            .where(func.date(MissingReport.created_at) == today)
        )
        or 0
    )
    return {status.value: int(count) for status, count in rows}, created
