"""``/auth``: sign in and the signed-in user."""

from fastapi import APIRouter

from app.api.deps import CurrentUserDep, SessionDep
from app.schemas.auth import CurrentUser, LoginRequest, LoginResult
from app.schemas.common import Envelope
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=Envelope[LoginResult])
async def login(body: LoginRequest, session: SessionDep) -> Envelope[LoginResult]:
    return Envelope(data=await auth_service.login(session, body.email, body.password))


@router.get("/me", response_model=Envelope[CurrentUser])
async def me(user: CurrentUserDep) -> Envelope[CurrentUser]:
    return Envelope(data=user)
