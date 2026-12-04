"""Creating and editing relief camps (admins only; the route checks the role)."""

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.camp import Camp
from app.models.enums import ActorType
from app.repositories import camps as camps_repo
from app.schemas.auth import CurrentUser
from app.schemas.camps import CampOut
from app.schemas.registry import CampCreate, CampUpdate
from app.services.audit import record_audit


def _name_taken() -> AppError:
    return AppError(
        "camp_name_taken",
        "A camp with this name already exists.",
        409,
        [{"field": "name", "message": "A camp with this name already exists."}],
    )


def camp_not_found() -> AppError:
    return AppError("not_found", "Camp not found.", 404)


async def create_camp(session: AsyncSession, actor: CurrentUser, data: CampCreate) -> CampOut:
    if await camps_repo.find_by_name(session, data.name) is not None:
        raise _name_taken()
    camp = Camp(name=data.name, district=data.district, address_text=data.address_text)
    session.add(camp)
    try:
        await session.flush()
    except IntegrityError as exc:  # a concurrent request took the name first
        await session.rollback()
        raise _name_taken() from exc
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=actor.id,
        action="camp_created",
        entity="camp",
        entity_id=camp.id,
        details={"name": camp.name, "district": camp.district},
    )
    await session.commit()
    await session.refresh(camp)
    return CampOut.model_validate(camp)


async def update_camp(
    session: AsyncSession, actor: CurrentUser, camp_id: uuid.UUID, data: CampUpdate
) -> CampOut:
    camp = await camps_repo.get(session, camp_id)
    if camp is None:
        raise camp_not_found()
    changes = data.model_dump(exclude_unset=True)
    if "name" in changes and await camps_repo.find_by_name(
        session, changes["name"], exclude_id=camp.id
    ):
        raise _name_taken()
    changed = [field for field, value in changes.items() if getattr(camp, field) != value]
    for field in changed:
        setattr(camp, field, changes[field])
    if changed:
        try:
            await session.flush()
        except IntegrityError as exc:
            await session.rollback()
            raise _name_taken() from exc
        await record_audit(
            session,
            actor_type=ActorType.USER,
            actor_id=actor.id,
            action="camp_updated",
            entity="camp",
            entity_id=camp.id,
            details={"fields": changed},
        )
        await session.commit()
        await session.refresh(camp)
    return CampOut.model_validate(camp)
