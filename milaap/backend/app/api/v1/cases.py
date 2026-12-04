"""Authenticated case desk API."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import CurrentUserDep, SessionDep, require_roles
from app.models.enums import Role
from app.schemas.auth import CurrentUser
from app.schemas.common import Envelope, Page, PageParams
from app.schemas.intake import (
    CaseCreate,
    CaseFilters,
    CaseOut,
    CaseSummary,
    CaseSummaryCounts,
    CaseUpdate,
    CloseCase,
    ManualMessage,
    MessageOut,
    RevealPhone,
)
from app.services import cases as service

router = APIRouter(prefix="/cases", tags=["cases"])
Lead = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.COORDINATOR))]


@router.get("/summary", response_model=Envelope[CaseSummaryCounts])
async def summary(_user: CurrentUserDep, session: SessionDep) -> Envelope[CaseSummaryCounts]:
    return Envelope(data=await service.get_summary(session))


@router.get("", response_model=Page[CaseSummary])
async def list_cases(
    _user: CurrentUserDep,
    session: SessionDep,
    filters: Annotated[CaseFilters, Depends()],
    params: Annotated[PageParams, Depends()],
) -> Page[CaseSummary]:
    return await service.list_cases(session, filters, params)


@router.post("", response_model=Envelope[CaseOut], status_code=status.HTTP_201_CREATED)
async def create_case(
    body: CaseCreate, user: CurrentUserDep, session: SessionDep
) -> Envelope[CaseOut]:
    return Envelope(data=await service.create_case(session, user, body))


@router.get("/{case_id}", response_model=Envelope[CaseOut])
async def get_case(
    case_id: uuid.UUID, _user: CurrentUserDep, session: SessionDep
) -> Envelope[CaseOut]:
    return Envelope(data=await service.get_case(session, case_id))


@router.patch("/{case_id}", response_model=Envelope[CaseOut])
async def update_case(
    case_id: uuid.UUID, body: CaseUpdate, user: CurrentUserDep, session: SessionDep
) -> Envelope[CaseOut]:
    return Envelope(data=await service.update_case(session, user, case_id, body))


@router.post("/{case_id}/close", response_model=Envelope[CaseOut])
async def close_case(
    case_id: uuid.UUID, body: CloseCase, user: Lead, session: SessionDep
) -> Envelope[CaseOut]:
    return Envelope(data=await service.close_case(session, user, case_id, body.reason))


@router.post("/{case_id}/messages", response_model=Envelope[MessageOut])
async def send_message(
    case_id: uuid.UUID, body: ManualMessage, user: Lead, session: SessionDep
) -> Envelope[MessageOut]:
    return Envelope(data=await service.send_manual(session, user, case_id, body.text))


@router.post("/{case_id}/reveal-phone", response_model=Envelope[RevealPhone])
async def reveal_phone(
    case_id: uuid.UUID, user: Lead, session: SessionDep
) -> Envelope[RevealPhone]:
    return Envelope(data=RevealPhone(phone=await service.reveal_phone(session, user, case_id)))
