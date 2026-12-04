"""Startup refuses missing or placeholder secrets outside `test`."""

import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError

from app.core.config import Settings

GOOD = {
    "jwt_secret": "j" + "wt-secret-for-settings-tests-0123456789abcdef",
    "data_encryption_key": Fernet.generate_key().decode(),
    "phone_hash_key": "p" + "hone-hash-key-for-settings-tests-0123456789",
}


def _settings(app_env: str, **overrides: str) -> Settings:
    values: dict[str, object] = {
        "database_url": "postgresql://localhost/milaap",
        "app_env": app_env,
        **GOOD,
        **overrides,
    }
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_real_secrets_are_accepted_in_production() -> None:
    settings = _settings("production")
    assert settings.jwt_expire_minutes == 480
    assert settings.record_retention_days == 90
    assert GOOD["jwt_secret"] not in repr(settings)


@pytest.mark.parametrize("app_env", ["development", "production"])
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("jwt_secret", ""),
        ("jwt_secret", "change-me"),
        ("jwt_secret", "CHANGEME"),
        ("jwt_secret", "<generate one>"),
        ("jwt_secret", "x" * 64),
        ("phone_hash_key", "your-secret-here"),
        ("data_encryption_key", ""),
        ("data_encryption_key", "placeholder"),
    ],
)
def test_placeholder_secrets_are_refused(app_env: str, field: str, value: str) -> None:
    with pytest.raises(ValidationError) as caught:
        _settings(app_env, **{field: value})
    message = str(caught.value)
    assert field.upper() in message
    assert "Milaap cannot start" in message


def test_short_secret_is_refused() -> None:
    with pytest.raises(ValidationError, match="at least 32 characters"):
        _settings("production", jwt_secret="short-but-not-a-placeholder")


def test_invalid_fernet_key_is_refused() -> None:
    with pytest.raises(ValidationError, match="not a valid Fernet key"):
        _settings("production", data_encryption_key="not-base64-but-long-enough-0123456789!")


def test_test_environment_generates_missing_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("JWT_SECRET", "DATA_ENCRYPTION_KEY", "PHONE_HASH_KEY"):
        monkeypatch.delenv(name, raising=False)
    first = Settings(_env_file=None, database_url="postgresql://localhost/m", app_env="test")  # type: ignore[arg-type]
    second = Settings(_env_file=None, database_url="postgresql://localhost/m", app_env="test")  # type: ignore[arg-type]
    assert len(first.jwt_secret.get_secret_value()) >= 32
    Fernet(first.data_encryption_key.get_secret_value().encode())
    assert first.jwt_secret.get_secret_value() != second.jwt_secret.get_secret_value()
