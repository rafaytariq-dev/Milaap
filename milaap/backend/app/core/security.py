"""Passwords, access tokens, encryption at rest and keyed hashing.

Every secret comes from settings at call time, so tests and key rotation see the current value.
"""

import hashlib
import hmac
import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.enums import Role

JWT_ALGORITHM = "HS256"

# argon2id with the library's current recommended parameters.
_password_hasher = PasswordHasher()


class TokenClaims(BaseModel):
    sub: uuid.UUID
    role: Role
    exp: datetime
    iat: datetime


def hash_password(plain: str) -> str:
    return _password_hasher.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _password_hasher.verify(hashed, plain)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(user_id: uuid.UUID, role: Role) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role.value,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> TokenClaims:
    """Return the claims of a valid token; raise ``AppError("invalid_token", 401)`` otherwise."""
    try:
        payload = jwt.decode(
            token,
            get_settings().jwt_secret.get_secret_value(),
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "role", "exp", "iat"]},
        )
        return TokenClaims.model_validate(payload)
    except jwt.ExpiredSignatureError as exc:
        raise AppError("invalid_token", "Your session has expired. Sign in again.", 401) from exc
    except (jwt.InvalidTokenError, ValidationError) as exc:
        raise AppError("invalid_token", "The access token is not valid.", 401) from exc


@lru_cache(maxsize=4)
def _fernet(key: str) -> Fernet:
    return Fernet(key.encode("ascii"))


def encrypt_text(plain: str) -> str:
    """Encrypt for storage (phone numbers, private-fact answers). Output is ASCII."""
    key = get_settings().data_encryption_key.get_secret_value()
    return _fernet(key).encrypt(plain.encode("utf-8")).decode("ascii")


def decrypt_text(token: str) -> str:
    key = get_settings().data_encryption_key.get_secret_value()
    try:
        return _fernet(key).decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise AppError("decryption_failed", "Stored data could not be decrypted.", 500) from exc


def keyed_hash(value: str) -> str:
    """HMAC-SHA256 of ``value`` with ``phone_hash_key``, hex: a stable lookup key."""
    key = get_settings().phone_hash_key.get_secret_value().encode("utf-8")
    return hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()
