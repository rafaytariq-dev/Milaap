"""``/auth``: sign in and the signed-in user."""

from fastapi import APIRouter, Request

from app.api.deps import CurrentUserDep, SessionDep
from app.core.rate_limit import client_ip, enforce_rate_limit
from app.schemas.auth import CurrentUser, LoginRequest, LoginResult
from app.schemas.common import Envelope
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=Envelope[LoginResult])
async def login(body: LoginRequest, request: Request, session: SessionDep) -> Envelope[LoginResult]:
    enforce_rate_limit(f"login:ip:{client_ip(request)}", capacity=5)
    enforce_rate_limit(f"login:email:{body.email.strip().lower()}", capacity=5)
    return Envelope(data=await auth_service.login(session, body.email, body.password))


@router.get("/me", response_model=Envelope[CurrentUser])
async def me(user: CurrentUserDep) -> Envelope[CurrentUser]:
    return Envelope(data=user)
