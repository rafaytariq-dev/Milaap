"""Application settings, loaded from environment variables and an optional ``.env`` file."""

import base64
import binascii
import secrets
import socket
from collections.abc import Callable
from functools import lru_cache
from typing import Annotated, Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

AppEnv = Literal["development", "test", "production"]
LlmProvider = Literal["gemini", "ollama", "scripted"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

# Values copied from documentation or examples. A secret equal to one of these (ignoring case)
# is treated as missing, so a half-configured deployment fails at startup instead of running
# with a guessable key.
_PLACEHOLDER_SECRETS = frozenset(
    {
        "",
        "change-me",
        "changeme",
        "change_me",
        "secret",
        "placeholder",
        "replace-me",
        "your-secret",
        "your-secret-here",
        "xxx",
        "test",
        "dev",
    }
)
_MIN_SECRET_LENGTH = 32


def _is_placeholder(value: str) -> bool:
    stripped = value.strip()
    lowered = stripped.lower()
    return (
        lowered in _PLACEHOLDER_SECRETS
        or lowered.startswith(("change", "your-", "your_", "<"))
        or len(set(stripped)) <= 2
    )


def _is_fernet_key(value: str) -> bool:
    try:
        return len(base64.urlsafe_b64decode(value.encode("ascii"))) == 32
    except (binascii.Error, ValueError, UnicodeEncodeError):
        return False


def _generate_fernet_key() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")


def _generate_token() -> str:
    return secrets.token_urlsafe(48)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: AppEnv = "development"
    log_level: LogLevel = "INFO"
    api_prefix: str = "/api/v1"

    # Neon `main` branch, direct connection string, pasted exactly as Neon shows it.
    database_url: SecretStr

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )

    llm_provider: LlmProvider = "gemini"
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    llm_model: str = ""
    llm_api_key: SecretStr = SecretStr("")
    llm_fallback_base_url: str = "http://localhost:11434/v1"
    llm_fallback_model: str = "qwen2.5:3b"
    llm_timeout_seconds: float = Field(default=30.0, gt=0)

    sms_gateway_url: str = ""
    sms_gateway_username: str = ""
    sms_gateway_password: SecretStr = SecretStr("")
    sms_webhook_secret: SecretStr = SecretStr("")
    sms_test_page_enabled: bool = False

    # Kernel: authentication, encryption at rest and retention.
    jwt_secret: SecretStr = SecretStr("")
    jwt_expire_minutes: int = Field(default=480, gt=0)
    data_encryption_key: SecretStr = SecretStr("")
    phone_hash_key: SecretStr = SecretStr("")
    record_retention_days: int = Field(default=90, gt=0)

    # Iteration 3: SMS delivery and durable background jobs.
    sms_sender: Literal["gateway", "test"] = "test"
    worker_enabled: bool = True
    worker_poll_seconds: float = Field(default=1.0, gt=0)
    worker_id: str = Field(default_factory=socket.gethostname)
    job_max_attempts: int = Field(default=5, ge=1)

    # Iteration 4: agent runtime, intake agent and matcher.
    agent_max_steps: int = Field(default=8, ge=1)
    agent_run_timeout_seconds: float = Field(default=90.0, gt=0)
    llm_max_retries: int = Field(default=2, ge=0)
    intake_debounce_seconds: int = Field(default=5, ge=0)
    intake_max_followups: int = Field(default=2, ge=0)
    match_threshold: float = Field(default=0.70, ge=0.0, le=1.0)
    match_candidate_floor: float = Field(default=0.40, ge=0.0, le=1.0)

    # Iteration 5 & 6: verification timings, budgets, production hardening and offline demo.
    verification_expiry_hours: int = Field(default=24, ge=1)
    reunification_check_hours: int = Field(default=24, ge=1)
    llm_daily_token_budget: int = Field(default=500_000, ge=1000)
    llm_max_runs_per_case_per_hour: int = Field(default=6, ge=1)
    allow_test_page_in_production: bool = False
    allow_scripted_in_production: bool = False
    scripted_scenario: str = ""
    rate_limit_enabled: bool = True

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("worker_id", mode="before")
    @classmethod
    def _default_worker_id(cls, value: object) -> object:
        return socket.gethostname() if value is None or value == "" else value

    @model_validator(mode="after")
    def _require_kernel_secrets(self) -> Self:
        """Refuse to start without real secrets; under `test`, generate throwaway ones."""
        generators: dict[str, Callable[[], str]] = {
            "jwt_secret": _generate_token,
            "data_encryption_key": _generate_fernet_key,
            "phone_hash_key": _generate_token,
        }
        problems: list[str] = []
        for name, generate in generators.items():
            value = getattr(self, name).get_secret_value()
            if _is_placeholder(value):
                if self.app_env == "test":
                    setattr(self, name, SecretStr(generate()))
                    continue
                problems.append(f"{name.upper()} is missing or is a placeholder value.")
            elif name == "data_encryption_key":
                if not _is_fernet_key(value):
                    problems.append(
                        "DATA_ENCRYPTION_KEY is not a valid Fernet key (32 url-safe base64 bytes)."
                    )
            elif len(value) < _MIN_SECRET_LENGTH:
                problems.append(f"{name.upper()} must be at least {_MIN_SECRET_LENGTH} characters.")
        if self.app_env == "production":
            if any(origin == "*" for origin in self.cors_origins):
                problems.append("CORS_ORIGINS cannot contain '*' in production.")
            if _is_placeholder(self.sms_webhook_secret.get_secret_value()):
                problems.append("SMS_WEBHOOK_SECRET is missing or is a placeholder in production.")
            if self.sms_test_page_enabled and not self.allow_test_page_in_production:
                problems.append(
                    "SMS_TEST_PAGE_ENABLED cannot be true in production without "
                    "ALLOW_TEST_PAGE_IN_PRODUCTION=true."
                )
            if self.llm_provider == "scripted" and not self.allow_scripted_in_production:
                problems.append(
                    "LLM_PROVIDER=scripted cannot be used in production without "
                    "ALLOW_SCRIPTED_IN_PRODUCTION=true."
                )

        if problems:
            raise ValueError(
                "Milaap cannot start: "
                + " ".join(problems)
                + " Generate values as described in backend/.env.example."
            )
        return self

    @property
    def llm_configured(self) -> bool:
        if self.llm_provider == "scripted":
            return True
        if self.llm_provider == "ollama":
            return bool(self.llm_model)
        return bool(self.llm_model and self.llm_api_key.get_secret_value())

    @property
    def sms_gateway_configured(self) -> bool:
        return bool(self.sms_gateway_url and self.sms_webhook_secret.get_secret_value())


@lru_cache
def get_settings() -> Settings:
    return Settings()
