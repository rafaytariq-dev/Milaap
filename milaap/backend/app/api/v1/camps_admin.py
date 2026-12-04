"""``POST /camps`` and ``PATCH /camps/{id}`` (admins). Listing lives in ``camps``."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import SessionDep, require_roles
from app.models.enums import Role
from app.schemas.auth import CurrentUser
from app.schemas.camps import CampOut
from app.schemas.common import Envelope
from app.schemas.registry import CampCreate, CampUpdate
from app.services import camps as camps_service

router = APIRouter(prefix="/camps", tags=["camps"])

AdminDep = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]


@router.post("", response_model=Envelope[CampOut], status_code=status.HTTP_201_CREATED)
async def create_camp(body: CampCreate, admin: AdminDep, session: SessionDep) -> Envelope[CampOut]:
    return Envelope(data=await camps_service.create_camp(session, admin, body))


@router.patch("/{camp_id}", response_model=Envelope[CampOut])
async def update_camp(
    camp_id: uuid.UUID, body: CampUpdate, admin: AdminDep, session: SessionDep
) -> Envelope[CampOut]:
    return Envelope(data=await camps_service.update_camp(session, admin, camp_id, body))
