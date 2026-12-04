"""Password hashing, access tokens, encryption at rest and keyed hashing."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    JWT_ALGORITHM,
    create_access_token,
    decode_access_token,
    decrypt_text,
    encrypt_text,
    hash_password,
    keyed_hash,
    verify_password,
)
from app.models.enums import Role


def test_password_hash_and_verify() -> None:
    hashed = hash_password("a long enough password")
    assert hashed.startswith("$argon2id$")
    assert "a long enough password" not in hashed
    assert verify_password("a long enough password", hashed)
    assert not verify_password("a different password", hashed)
    assert not verify_password("anything", "not-a-hash")


def test_same_password_hashes_differently() -> None:
    assert hash_password("same password here") != hash_password("same password here")


def test_token_round_trip() -> None:
    user_id = uuid.uuid4()
    claims = decode_access_token(create_access_token(user_id, Role.COORDINATOR))
    assert claims.sub == user_id
    assert claims.role is Role.COORDINATOR
    expected = timedelta(minutes=get_settings().jwt_expire_minutes)
    assert abs((claims.exp - claims.iat) - expected) < timedelta(seconds=2)


def _signed(payload: dict[str, object], secret: str | None = None) -> str:
    key = secret or get_settings().jwt_secret.get_secret_value()
    return jwt.encode(payload, key, algorithm=JWT_ALGORITHM)


def test_expired_token_is_rejected() -> None:
    past = datetime.now(UTC) - timedelta(hours=2)
    token = _signed(
        {"sub": str(uuid.uuid4()), "role": "admin", "iat": past, "exp": past + timedelta(hours=1)}
    )
    with pytest.raises(AppError) as caught:
        decode_access_token(token)
    assert caught.value.code == "invalid_token"
    assert caught.value.status_code == 401


@pytest.mark.parametrize(
    "token",
    [
        pytest.param("not.a.token", id="garbage"),
        pytest.param("", id="empty"),
    ],
)
def test_malformed_token_is_rejected(token: str) -> None:
    with pytest.raises(AppError) as caught:
        decode_access_token(token)
    assert caught.value.code == "invalid_token"


def test_tampered_token_is_rejected() -> None:
    token = create_access_token(uuid.uuid4(), Role.VOLUNTEER)
    header, _payload, signature = token.split(".")
    forged = _signed(
        {
            "sub": str(uuid.uuid4()),
            "role": "admin",
            "iat": datetime.now(UTC),
            "exp": datetime.now(UTC) + timedelta(hours=1),
        },
        secret="an attacker's guess at the signing secret, long enough",
    )
    for bad in (f"{header}.{forged.split('.')[1]}.{signature}", forged):
        with pytest.raises(AppError) as caught:
            decode_access_token(bad)
        assert caught.value.code == "invalid_token"


def test_token_with_unknown_role_is_rejected() -> None:
    now = datetime.now(UTC)
    token = _signed(
        {"sub": str(uuid.uuid4()), "role": "superuser", "iat": now, "exp": now + timedelta(1)}
    )
    with pytest.raises(AppError):
        decode_access_token(token)


def test_token_missing_claims_is_rejected() -> None:
    token = _signed({"sub": str(uuid.uuid4()), "exp": datetime.now(UTC) + timedelta(hours=1)})
    with pytest.raises(AppError):
        decode_access_token(token)


def test_encrypt_decrypt_round_trip() -> None:
    plain = "Sana — سنا"
    token = encrypt_text(plain)
    assert plain not in token
    assert token.isascii()
    assert encrypt_text(plain) != token
    assert decrypt_text(token) == plain


def test_decrypt_rejects_tampered_ciphertext() -> None:
    token = encrypt_text("secret answer")
    tampered = token[:-4] + ("AAAA" if not token.endswith("AAAA") else "BBBB")
    with pytest.raises(AppError) as caught:
        decrypt_text(tampered)
    assert caught.value.code == "decryption_failed"


def test_keyed_hash_is_stable_and_keyed(monkeypatch: pytest.MonkeyPatch) -> None:
    first = keyed_hash("+923001234567")
    assert first == keyed_hash("+923001234567")
    assert first != keyed_hash("+923001234568")
    assert len(first) == 64
    assert "923001234567" not in first

    monkeypatch.setenv("PHONE_HASH_KEY", "x" * 10 + "another-key-for-this-test-only-abc")
    get_settings.cache_clear()
    try:
        assert keyed_hash("+923001234567") != first
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
    assert keyed_hash("+923001234567") == first
