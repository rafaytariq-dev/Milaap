"""Found-person and private-fact queries."""

import uuid
from dataclasses import dataclass

from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.camp import Camp
from app.models.found_person import FoundPerson, FoundStatus
from app.models.private_fact import PrivateFact
from app.models.user import User


@dataclass(frozen=True)
class SearchFilters:
    camp_id: uuid.UUID | None = None
    status: FoundStatus | None = None
    is_minor: bool | None = None
    min_age: int | None = None
    max_age: int | None = None
    # Free-text search, already split by the service.
    ref_no: str | None = None
    text: str | None = None
    token_variant_groups: tuple[tuple[str, ...], ...] = ()


def _conditions(filters: SearchFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if filters.camp_id is not None:
        conditions.append(FoundPerson.camp_id == filters.camp_id)
    if filters.status is not None:
        conditions.append(FoundPerson.status == filters.status)
    if filters.is_minor is not None:
        conditions.append(FoundPerson.is_minor.is_(filters.is_minor))
    if filters.min_age is not None:
        conditions.append(FoundPerson.approx_age >= filters.min_age)
    if filters.max_age is not None:
        conditions.append(FoundPerson.approx_age <= filters.max_age)

    matches: list[ColumnElement[bool]] = []
    if filters.ref_no:
        matches.append(FoundPerson.ref_no == filters.ref_no)
    if filters.text:
        # pg_trgm similarity above the server threshold (0.3); served by the GIN trigram index.
        matches.append(FoundPerson.name.op("%")(filters.text))
    if filters.token_variant_groups:
        # Every query word must share a variant with the stored name (GIN index on the array).
        matches.append(
            and_(
                *(
                    FoundPerson.name_variants.overlap(list(group))
                    for group in filters.token_variant_groups
                )
            )
        )
    if matches:
        conditions.append(or_(*matches))
    return conditions


async def search(
    session: AsyncSession, filters: SearchFilters, *, offset: int, limit: int
) -> tuple[list[tuple[FoundPerson, str]], int]:
    """A page of people (with their camp name), newest first, and the total that match."""
    conditions = _conditions(filters)
    rows = (
        await session.execute(
            select(FoundPerson, Camp.name, func.count().over())
            .join(Camp, Camp.id == FoundPerson.camp_id)
            .where(*conditions)
            .order_by(FoundPerson.created_at.desc(), FoundPerson.ref_no.desc())
            .offset(offset)
            .limit(limit)
        )
    ).all()
    if rows:
        total = int(rows[0][2])
    elif offset == 0:
        total = 0
    else:
        total = int(
            await session.scalar(select(func.count()).select_from(FoundPerson).where(*conditions))
            or 0
        )
    return [(row[0], row[1]) for row in rows], total


async def get_with_names(
    session: AsyncSession, person_id: uuid.UUID
) -> tuple[FoundPerson, str, str] | None:
    """The person, their camp's name and the registering user's name."""
    row = (
        await session.execute(
            select(FoundPerson, Camp.name, User.full_name)
            .join(Camp, Camp.id == FoundPerson.camp_id)
            .join(User, User.id == FoundPerson.registered_by)
            .where(FoundPerson.id == person_id)
        )
    ).first()
    return None if row is None else (row[0], row[1], row[2])


async def get(session: AsyncSession, person_id: uuid.UUID) -> FoundPerson | None:
    return await session.get(FoundPerson, person_id)


async def list_facts(session: AsyncSession, person_id: uuid.UUID) -> list[PrivateFact]:
    return list(
        (
            await session.scalars(
                select(PrivateFact)
                .where(PrivateFact.found_person_id == person_id)
                .order_by(PrivateFact.created_at, PrivateFact.id)
            )
        ).all()
    )


async def count_facts(session: AsyncSession, person_id: uuid.UUID) -> int:
    return int(
        await session.scalar(
            select(func.count())
            .select_from(PrivateFact)
            .where(PrivateFact.found_person_id == person_id)
        )
        or 0
    )


async def get_fact(
    session: AsyncSession, person_id: uuid.UUID, fact_id: uuid.UUID
) -> PrivateFact | None:
    return await session.scalar(
        select(PrivateFact).where(
            PrivateFact.id == fact_id, PrivateFact.found_person_id == person_id
        )
    )
