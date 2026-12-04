"""Camp queries."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.camp import Camp


async def get(session: AsyncSession, camp_id: uuid.UUID) -> Camp | None:
    return await session.get(Camp, camp_id)


async def find_by_name(
    session: AsyncSession, name: str, *, exclude_id: uuid.UUID | None = None
) -> Camp | None:
    """The camp with this name, ignoring case and surrounding spaces."""
    stmt = select(Camp).where(func.lower(Camp.name) == name.strip().lower())
    if exclude_id is not None:
        stmt = stmt.where(Camp.id != exclude_id)
    return await session.scalar(stmt)
