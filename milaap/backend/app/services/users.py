"""Managing staff accounts (admins only; the route checks the role).

Passwords are hashed immediately and never returned, logged or written to the audit log.
"""

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import hash_password
from app.models.enums import ActorType, Role
from app.models.user import User
from app.repositories import camps as camps_repo
from app.repositories import users as users_repo
from app.schemas.auth import CurrentUser
from app.schemas.common import Page, PageParams
from app.schemas.registry import PasswordReset, UserCreate, UserFilters, UserOut, UserUpdate
from app.services.audit import record_audit


def _field_error(code: str, message: str, status_code: int, field: str) -> AppError:
    return AppError(code, message, status_code, [{"field": field, "message": message}])


def _email_taken() -> AppError:
    return _field_error("email_taken", "An account with this email already exists.", 409, "email")


def _user_not_found() -> AppError:
    return AppError("not_found", "User not found.", 404)


async def _camp_name(session: AsyncSession, camp_id: uuid.UUID | None) -> str | None:
    if camp_id is None:
        return None
    camp = await camps_repo.get(session, camp_id)
    if camp is None:
        raise _field_error("camp_not_found", "This camp does not exist.", 422, "camp_id")
    return camp.name


def _to_out(user: User, camp_name: str | None) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        camp_id=user.camp_id,
        camp_name=camp_name,
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


async def list_users(
    session: AsyncSession, filters: UserFilters, params: PageParams
) -> Page[UserOut]:
    rows, total = await users_repo.list_page(
        session,
        role=filters.role,
        camp_id=filters.camp_id,
        q=filters.q,
        offset=params.offset,
        limit=params.limit,
    )
    return Page(
        data=[_to_out(user, camp_name) for user, camp_name in rows], meta=params.meta(total)
    )


async def create_user(session: AsyncSession, actor: CurrentUser, data: UserCreate) -> UserOut:
    camp_name = await _camp_name(session, data.camp_id)
    if await users_repo.get_by_email(session, data.email) is not None:
        raise _email_taken()
    user = User(
        email=data.email,
        full_name=data.full_name,
        role=data.role,
        camp_id=data.camp_id,
        is_active=True,
        password_hash=hash_password(data.password),
    )
    session.add(user)
    try:
        await session.flush()
    except IntegrityError as exc:  # a concurrent request took the email first
        await session.rollback()
        raise _email_taken() from exc
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=actor.id,
        action="user_created",
        entity="user",
        entity_id=user.id,
        details={"role": user.role.value, "camp_id": str(user.camp_id) if user.camp_id else None},
    )
    await session.commit()
    await session.refresh(user)
    return _to_out(user, camp_name)


async def update_user(
    session: AsyncSession, actor: CurrentUser, user_id: uuid.UUID, data: UserUpdate
) -> UserOut:
    user = await users_repo.get(session, user_id)
    if user is None:
        raise _user_not_found()
    changes = data.model_dump(exclude_unset=True)

    if user.id == actor.id:
        if changes.get("is_active") is False:
            raise _field_error(
                "cannot_deactivate_self",
                "You cannot deactivate your own account.",
                409,
                "is_active",
            )
        if "role" in changes and changes["role"] is not Role.ADMIN:
            raise _field_error(
                "cannot_demote_self", "You cannot remove your own admin role.", 409, "role"
            )

    role = changes.get("role", user.role)
    camp_id = changes.get("camp_id", user.camp_id)
    if role is Role.VOLUNTEER and camp_id is None:
        raise _field_error("camp_required", "Volunteers must belong to a camp.", 422, "camp_id")
    camp_name = await _camp_name(session, camp_id)

    changed = [field for field, value in changes.items() if getattr(user, field) != value]
    for field in changed:
        setattr(user, field, changes[field])
    if changed:
        await record_audit(
            session,
            actor_type=ActorType.USER,
            actor_id=actor.id,
            action="user_updated",
            entity="user",
            entity_id=user.id,
            details={
                "fields": changed,
                **({"is_active": user.is_active} if "is_active" in changed else {}),
                **({"role": user.role.value} if "role" in changed else {}),
            },
        )
        await session.commit()
        await session.refresh(user)
    return _to_out(user, camp_name)


async def reset_password(
    session: AsyncSession, actor: CurrentUser, user_id: uuid.UUID, data: PasswordReset
) -> UserOut:
    user = await users_repo.get(session, user_id)
    if user is None:
        raise _user_not_found()
    user.password_hash = hash_password(data.password)
    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=actor.id,
        action="user_password_reset",
        entity="user",
        entity_id=user.id,
    )
    await session.commit()
    await session.refresh(user)
    return _to_out(user, await _camp_name(session, user.camp_id))
