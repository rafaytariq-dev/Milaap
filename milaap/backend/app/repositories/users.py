"""Staff account queries."""

import uuid

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.camp import Camp
from app.models.enums import Role
from app.models.user import User


def escape_like(text: str) -> str:
    """Escape LIKE wildcards so user input matches literally (escape character: backslash)."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def get(session: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await session.get(User, user_id)


async def get_by_email(session: AsyncSession, email: str) -> User | None:
    return await session.scalar(select(User).where(User.email == email))


async def list_page(
    session: AsyncSession,
    *,
    role: Role | None,
    camp_id: uuid.UUID | None,
    q: str | None,
    offset: int,
    limit: int,
) -> tuple[list[tuple[User, str | None]], int]:
    """Users with their camp name, sorted by name, and the total matching the filters."""
    conditions: list[ColumnElement[bool]] = []
    if role is not None:
        conditions.append(User.role == role)
    if camp_id is not None:
        conditions.append(User.camp_id == camp_id)
    if q:
        pattern = f"%{escape_like(q)}%"
        conditions.append(
            or_(User.full_name.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\"))
        )

    rows = list(
        (
            await session.execute(
                select(User, Camp.name, func.count().over())
                .outerjoin(Camp, Camp.id == User.camp_id)
                .where(*conditions)
                .order_by(func.lower(User.full_name), User.email)
                .offset(offset)
                .limit(limit)
            )
        ).all()
    )
    if rows:
        total = int(rows[0][2])
    elif offset == 0:
        total = 0
    else:
        total = int(
            await session.scalar(select(func.count()).select_from(User).where(*conditions)) or 0
        )
    return [(row[0], row[1]) for row in rows], total
