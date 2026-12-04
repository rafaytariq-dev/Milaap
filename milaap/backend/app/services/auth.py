"""Signing in. Wrong email and wrong password are indistinguishable to the caller."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.enums import ActorType
from app.models.user import User
from app.schemas.auth import CurrentUser, LoginResult
from app.services.audit import record_audit

# Verified against when the email is unknown, so both failures take the same time.
_DUMMY_HASH = hash_password("milaap-timing-equaliser-not-a-real-password")


def _invalid_credentials() -> AppError:
    return AppError("invalid_credentials", "The email or password is incorrect.", 401)


async def login(session: AsyncSession, email: str, password: str) -> LoginResult:
    user = await session.scalar(select(User).where(User.email == email))

    if user is None:
        verify_password(password, _DUMMY_HASH)
        await record_audit(
            session,
            actor_type=ActorType.USER,
            actor_id=None,
            action="login_failed",
            entity="user",
            details={"email": email, "reason": "unknown_email"},
        )
        await session.commit()
        raise _invalid_credentials()

    if not verify_password(password, user.password_hash):
        await record_audit(
            session,
            actor_type=ActorType.USER,
            actor_id=user.id,
            action="login_failed",
            entity="user",
            entity_id=user.id,
            details={"reason": "wrong_password"},
        )
        await session.commit()
        raise _invalid_credentials()

    if not user.is_active:
        await record_audit(
            session,
            actor_type=ActorType.USER,
            actor_id=user.id,
            action="login_failed",
            entity="user",
            entity_id=user.id,
            details={"reason": "account_disabled"},
        )
        await session.commit()
        raise AppError(
            "account_disabled", "This account has been disabled. Contact an administrator.", 403
        )

    await record_audit(
        session,
        actor_type=ActorType.USER,
        actor_id=user.id,
        action="login_succeeded",
        entity="user",
        entity_id=user.id,
    )
    await session.commit()
    settings = get_settings()
    return LoginResult(
        access_token=create_access_token(user.id, user.role),
        expires_in=settings.jwt_expire_minutes * 60,
        user=CurrentUser.model_validate(user),
    )
