"""Request dependencies: database session, signed-in user and role checks."""

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import decode_access_token
from app.db.session import get_session
from app.models.enums import Role
from app.models.user import User
from app.schemas.auth import CurrentUser

SessionDep = Annotated[AsyncSession, Depends(get_session)]

_bearer = HTTPBearer(auto_error=False)


def _not_authenticated() -> AppError:
    return AppError("not_authenticated", "Sign in to continue.", 401)


async def get_current_user(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> CurrentUser:
    """The active user named by the ``Authorization: Bearer`` token, or 401."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _not_authenticated()
    try:
        claims = decode_access_token(credentials.credentials)
    except AppError as exc:
        raise _not_authenticated() from exc
    user = await session.get(User, claims.sub)
    if user is None or not user.is_active:
        raise _not_authenticated()
    return CurrentUser.model_validate(user)


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]


def require_roles(*roles: Role) -> Callable[[CurrentUser], Awaitable[CurrentUser]]:
    """Dependency factory: the signed-in user if their role is one of ``roles``, else 403."""
    allowed = frozenset(roles)

    async def dependency(user: CurrentUserDep) -> CurrentUser:
        if user.role not in allowed:
            raise AppError("forbidden", "You do not have permission to do this.", 403)
        return user

    return dependency
