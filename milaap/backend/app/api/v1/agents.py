"""Agent runs, step timelines, match candidates and manual re-run endpoints."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import CurrentUserDep, SessionDep, require_roles
from app.models.enums import Role
from app.schemas.agents import (
    AgentRunDetailOut,
    AgentRunOut,
    EnqueuedJobOut,
    MatchCandidateOut,
)
from app.schemas.auth import CurrentUser
from app.schemas.common import Envelope
from app.services import agents_api as service
from app.services.run_log import export_case_run_log

router = APIRouter(tags=["agents"])
Lead = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.COORDINATOR))]


@router.get("/cases/{case_id}/runs", response_model=Envelope[list[AgentRunOut]])
async def list_case_runs(
    case_id: uuid.UUID, _user: CurrentUserDep, session: SessionDep
) -> Envelope[list[AgentRunOut]]:
    return Envelope(data=await service.list_case_runs(session, case_id))


@router.get("/runs/{run_id}", response_model=Envelope[AgentRunDetailOut])
async def get_run_detail(
    run_id: uuid.UUID, _user: CurrentUserDep, session: SessionDep
) -> Envelope[AgentRunDetailOut]:
    return Envelope(data=await service.get_run_detail(session, run_id))


@router.get("/cases/{case_id}/candidates", response_model=Envelope[list[MatchCandidateOut]])
async def list_case_candidates(
    case_id: uuid.UUID, _user: CurrentUserDep, session: SessionDep
) -> Envelope[list[MatchCandidateOut]]:
    return Envelope(data=await service.list_case_candidates(session, case_id))


@router.post(
    "/cases/{case_id}/rerun-intake",
    response_model=Envelope[EnqueuedJobOut],
    status_code=status.HTTP_202_ACCEPTED,
)
async def rerun_intake(
    case_id: uuid.UUID, user: Lead, session: SessionDep
) -> Envelope[EnqueuedJobOut]:
    return Envelope(data=await service.rerun_intake(session, user, case_id))


@router.post(
    "/cases/{case_id}/rerun-match",
    response_model=Envelope[EnqueuedJobOut],
    status_code=status.HTTP_202_ACCEPTED,
)
async def rerun_match(
    case_id: uuid.UUID, user: Lead, session: SessionDep
) -> Envelope[EnqueuedJobOut]:
    return Envelope(data=await service.rerun_match(session, user, case_id))


@router.get("/cases/{case_id}/run-log.md")
async def download_run_log(
    case_id: uuid.UUID, _user: Lead, session: SessionDep
) -> Response:
    markdown = await export_case_run_log(session, case_id)
    return Response(
        content=markdown,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="run-log-{case_id}.md"'},
    )
