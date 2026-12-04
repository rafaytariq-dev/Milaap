"""``/found-persons``: the registry of people found without their families."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import CurrentUserDep, SessionDep, require_roles
from app.models.enums import Role
from app.schemas.auth import CurrentUser
from app.schemas.common import Envelope, Page, PageParams
from app.schemas.registry import (
    FactDeleted,
    FactIn,
    FactOut,
    FoundPersonCreate,
    FoundPersonFilters,
    FoundPersonOut,
    FoundPersonSummary,
    FoundPersonUpdate,
    StatusChange,
)
from app.services import found_persons as service

router = APIRouter(prefix="/found-persons", tags=["found persons"])

StaffLeadDep = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.COORDINATOR))]


@router.get("/fact-topics", response_model=Envelope[list[str]])
async def fact_topics(_user: CurrentUserDep) -> Envelope[list[str]]:
    return Envelope(data=list(service.FACT_TOPICS))


@router.get("", response_model=Page[FoundPersonSummary])
async def list_found_persons(
    user: CurrentUserDep,
    session: SessionDep,
    filters: Annotated[FoundPersonFilters, Depends()],
    params: Annotated[PageParams, Depends()],
) -> Page[FoundPersonSummary]:
    return await service.list_found_persons(session, user, filters, params)


@router.post("", response_model=Envelope[FoundPersonOut], status_code=status.HTTP_201_CREATED)
async def create_found_person(
    body: FoundPersonCreate, user: CurrentUserDep, session: SessionDep
) -> Envelope[FoundPersonOut]:
    return Envelope(data=await service.create_found_person(session, user, body))


@router.get("/{person_id}", response_model=Envelope[FoundPersonOut])
async def get_found_person(
    person_id: uuid.UUID, user: CurrentUserDep, session: SessionDep
) -> Envelope[FoundPersonOut]:
    return Envelope(data=await service.get_found_person(session, user, person_id))


@router.patch("/{person_id}", response_model=Envelope[FoundPersonOut])
async def update_found_person(
    person_id: uuid.UUID, body: FoundPersonUpdate, user: CurrentUserDep, session: SessionDep
) -> Envelope[FoundPersonOut]:
    return Envelope(data=await service.update_found_person(session, user, person_id, body))


@router.post("/{person_id}/status", response_model=Envelope[FoundPersonOut])
async def change_status(
    person_id: uuid.UUID, body: StatusChange, user: StaffLeadDep, session: SessionDep
) -> Envelope[FoundPersonOut]:
    return Envelope(data=await service.change_status(session, user, person_id, body))


@router.post(
    "/{person_id}/facts", response_model=Envelope[FactOut], status_code=status.HTTP_201_CREATED
)
async def add_fact(
    person_id: uuid.UUID, body: FactIn, user: CurrentUserDep, session: SessionDep
) -> Envelope[FactOut]:
    return Envelope(data=await service.add_fact(session, user, person_id, body))


@router.delete("/{person_id}/facts/{fact_id}", response_model=Envelope[FactDeleted])
async def delete_fact(
    person_id: uuid.UUID, fact_id: uuid.UUID, user: StaffLeadDep, session: SessionDep
) -> Envelope[FactDeleted]:
    return Envelope(data=await service.delete_fact(session, user, person_id, fact_id))
