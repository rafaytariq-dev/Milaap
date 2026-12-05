"""Camp desk reunification listing, handover completion and cancellation."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentUserDep, SessionDep, require_roles
from app.core.rate_limit import enforce_rate_limit
from app.models.enums import Role
from app.models.verification import ReunificationStatus
from app.schemas.auth import CurrentUser
from app.schemas.common import Envelope
from app.schemas.verification import (
    HandoverCompleteIn,
    ReunificationActionOut,
    ReunificationCancelIn,
    ReunificationSummaryOut,
)
from app.services import reunifications as service

router = APIRouter(prefix="/reunifications", tags=["reunifications"])
Lead = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.COORDINATOR))]


@router.get("", response_model=Envelope[list[ReunificationSummaryOut]])
async def list_reunifications(
    user: CurrentUserDep,
    session: SessionDep,
    camp_id: Annotated[uuid.UUID | None, Query()] = None,
    status: Annotated[ReunificationStatus | None, Query()] = None,
) -> Envelope[list[ReunificationSummaryOut]]:
    rows = await service.list_reunifications(
        session, user, camp_id=camp_id, status_filter=status
    )
    return Envelope(data=[ReunificationSummaryOut.model_validate(r) for r in rows])


@router.post("/{reunification_id}/complete", response_model=Envelope[ReunificationActionOut])
async def complete_handover(
    reunification_id: uuid.UUID,
    payload: HandoverCompleteIn,
    user: CurrentUserDep,
    session: SessionDep,
) -> Envelope[ReunificationActionOut]:
    enforce_rate_limit(f"handover:user:{user.id}", capacity=20)
    reun = await service.complete_handover(session, user, reunification_id, payload.pickup_code)
    return Envelope(data=ReunificationActionOut.model_validate(reun, from_attributes=True))


@router.post("/{reunification_id}/cancel", response_model=Envelope[ReunificationActionOut])
async def cancel_reunification(
    reunification_id: uuid.UUID,
    payload: ReunificationCancelIn,
    user: Lead,
    session: SessionDep,
) -> Envelope[ReunificationActionOut]:
    reun = await service.cancel_reunification(session, user, reunification_id, payload.note)
    return Envelope(data=ReunificationActionOut.model_validate(reun, from_attributes=True))
