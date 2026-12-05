"""Coordinator approval queue, match card and decision endpoints."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUserDep, SessionDep, require_roles
from app.core.rate_limit import enforce_rate_limit
from app.models.enums import Role
from app.schemas.auth import CurrentUser
from app.schemas.common import Envelope
from app.schemas.verification import (
    ApprovalQueueItemOut,
    MatchCardOut,
    MatchDecisionIn,
    MatchDecisionOut,
    VerificationTimelineItemOut,
)
from app.services import approvals as service

router = APIRouter(tags=["approvals"])
Lead = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.COORDINATOR))]


@router.get("/approvals", response_model=Envelope[list[ApprovalQueueItemOut]])
async def list_approvals(_user: Lead, session: SessionDep) -> Envelope[list[ApprovalQueueItemOut]]:
    return Envelope(data=await service.list_approvals(session))


@router.get("/matches/{candidate_id}", response_model=Envelope[MatchCardOut])
async def get_match_card(
    candidate_id: uuid.UUID, _user: Lead, session: SessionDep
) -> Envelope[MatchCardOut]:
    return Envelope(data=await service.get_match_card(session, candidate_id))


@router.post("/matches/{candidate_id}/decision", response_model=Envelope[MatchDecisionOut])
async def decide_match(
    candidate_id: uuid.UUID, payload: MatchDecisionIn, user: Lead, session: SessionDep
) -> Envelope[MatchDecisionOut]:
    enforce_rate_limit(f"decision:user:{user.id}", capacity=20)
    return Envelope(data=await service.decide_match(session, user, candidate_id, payload))


@router.get(
    "/cases/{case_id}/verifications", response_model=Envelope[list[VerificationTimelineItemOut]]
)
async def list_case_verifications(
    case_id: uuid.UUID, _user: CurrentUserDep, session: SessionDep
) -> Envelope[list[VerificationTimelineItemOut]]:
    return Envelope(data=await service.list_case_verifications(session, case_id))
