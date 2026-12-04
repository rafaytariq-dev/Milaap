"""``/users``: staff accounts (admins only)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import SessionDep, require_roles
from app.models.enums import Role
from app.schemas.auth import CurrentUser
from app.schemas.common import Envelope, Page, PageParams
from app.schemas.registry import PasswordReset, UserCreate, UserFilters, UserOut, UserUpdate
from app.services import users as users_service

router = APIRouter(prefix="/users", tags=["users"])

AdminDep = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]


@router.get("", response_model=Page[UserOut])
async def list_users(
    admin: AdminDep,
    session: SessionDep,
    filters: Annotated[UserFilters, Depends()],
    params: Annotated[PageParams, Depends()],
) -> Page[UserOut]:
    return await users_service.list_users(session, filters, params)


@router.post("", response_model=Envelope[UserOut], status_code=status.HTTP_201_CREATED)
async def create_user(body: UserCreate, admin: AdminDep, session: SessionDep) -> Envelope[UserOut]:
    return Envelope(data=await users_service.create_user(session, admin, body))


@router.patch("/{user_id}", response_model=Envelope[UserOut])
async def update_user(
    user_id: uuid.UUID, body: UserUpdate, admin: AdminDep, session: SessionDep
) -> Envelope[UserOut]:
    return Envelope(data=await users_service.update_user(session, admin, user_id, body))


@router.post("/{user_id}/reset-password", response_model=Envelope[UserOut])
async def reset_password(
    user_id: uuid.UUID, body: PasswordReset, admin: AdminDep, session: SessionDep
) -> Envelope[UserOut]:
    return Envelope(data=await users_service.reset_password(session, admin, user_id, body))
