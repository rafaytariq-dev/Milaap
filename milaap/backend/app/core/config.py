"""Application settings, loaded from environment variables and an optional ``.env`` file."""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

AppEnv = Literal["development", "test", "production"]
LlmProvider = Literal["gemini", "ollama", "scripted"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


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
