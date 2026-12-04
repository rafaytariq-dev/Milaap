"""Pure unit tests for database URL normalisation. No network."""

import ssl

import pytest
from pydantic import SecretStr
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.db.url import CONNECT_TIMEOUT_SECONDS, build_engine_config, redact

NEON_DIRECT = (
    "postgresql://neondb_owner:s3cretPass@ep-cool-lake-a1b2c3.ap-southeast-1.aws.neon.tech"
    "/neondb?sslmode=require&channel_binding=require&application_name=milaap"
)
NEON_POOLED = (
    "postgresql://neondb_owner:s3cretPass@ep-cool-lake-a1b2c3-pooler.ap-southeast-1.aws.neon.tech"
    "/neondb?sslmode=require&channel_binding=require"
)
LOCAL = "postgresql://postgres:localpw@localhost:5432/milaap"


def test_neon_url_is_normalised_for_asyncpg() -> None:
    config = build_engine_config(NEON_DIRECT)
    url = make_url(config.url)

    assert url.drivername == "postgresql+asyncpg"
    assert "sslmode" not in url.query
    assert "channel_binding" not in url.query
    assert url.query["application_name"] == "milaap"
    assert url.password == "s3cretPass"
    assert url.host == "ep-cool-lake-a1b2c3.ap-southeast-1.aws.neon.tech"

    context = config.connect_args["ssl"]
    assert isinstance(context, ssl.SSLContext)
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True
    assert config.connect_args["timeout"] == CONNECT_TIMEOUT_SECONDS == 10


@pytest.mark.parametrize(
    "scheme", ["postgres", "postgresql", "postgresql+asyncpg"], ids=["postgres", "pg", "asyncpg"]
)
def test_schemes_are_normalised(scheme: str) -> None:
    config = build_engine_config(f"{scheme}://u:p@db.example.com:5432/app")
    assert config.url.startswith("postgresql+asyncpg://")


def test_unsupported_scheme_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unsupported database URL scheme"):
        build_engine_config("mysql://u:p@localhost/app")


def test_pooled_host_disables_statement_caches_and_pooling() -> None:
    config = build_engine_config(NEON_POOLED)
    assert config.is_pooled is True
    assert config.use_null_pool is True
    assert config.connect_args["statement_cache_size"] == 0
    assert make_url(config.url).query["prepared_statement_cache_size"] == "0"


def test_direct_host_keeps_statement_caches_and_pooling() -> None:
    config = build_engine_config(NEON_DIRECT)
    assert config.is_pooled is False
    assert config.use_null_pool is False
    assert "statement_cache_size" not in config.connect_args
    assert "prepared_statement_cache_size" not in make_url(config.url).query


def test_local_url_without_sslmode_gets_no_ssl() -> None:
    config = build_engine_config(LOCAL)
    assert "ssl" not in config.connect_args
    assert config.connect_args["timeout"] == 10


@pytest.mark.parametrize("sslmode", ["require", "verify-ca", "verify-full"])
def test_local_url_with_verifying_sslmode_gets_ssl(sslmode: str) -> None:
    config = build_engine_config(f"{LOCAL}?sslmode={sslmode}")
    assert isinstance(config.connect_args["ssl"], ssl.SSLContext)


def test_redact_hides_password() -> None:
    redacted = redact(NEON_DIRECT)
    assert "s3cretPass" not in redacted
    assert "neondb_owner:***@" in redacted


def test_redact_url_without_password_is_unchanged() -> None:
    assert redact("postgresql://localhost/milaap") == "postgresql://localhost/milaap"


def test_password_never_appears_in_settings_repr() -> None:
    settings = Settings(
        database_url=SecretStr(NEON_DIRECT),
        llm_api_key=SecretStr("AIza-secret-key"),
        sms_gateway_password=SecretStr("gateway-secret"),
        sms_webhook_secret=SecretStr("webhook-secret"),
        _env_file=None,
    )
    text = repr(settings) + str(settings)
    for secret in ("s3cretPass", "AIza-secret-key", "gateway-secret", "webhook-secret"):
        assert secret not in text
