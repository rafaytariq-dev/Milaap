"""Model client abstraction, resilient retry/fallback and scripted test/demo provider.

Gemini OpenAI-compatibility documentation:
- URL: https://ai.google.dev/gemini-api/docs/openai
- Verified date: 2026-12-05
- Base URL: https://generativelanguage.googleapis.com/v1beta/openai/
- Tool calling: standard OpenAI ``tools=[{"type": "function", "function": {...}}]`` and
  ``tool_choice`` (``"required"`` or ``"auto"``).
"""

import asyncio
import logging
import random
import time
from collections import deque
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

import openai

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ToolCall:
    id: str
    name: str
    arguments_json: str


@dataclass(frozen=True, slots=True)
class ModelReply:
    text: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    model: str = ""
    provider: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0


class ModelUnavailable(RuntimeError):  # noqa: N818
    """Raised when both primary and fallback model providers fail."""


class ModelClient(Protocol):
    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: str = "required",
    ) -> ModelReply: ...


class LlmCallError(RuntimeError):
    """Internal error carrying HTTP status and retryability for ResilientModel."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool = False,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable
        self.retry_after = retry_after


def _parse_retry_after(headers: Any) -> float | None:
    if not headers:
        return None
    raw = headers.get("retry-after") or headers.get("Retry-After")
    if raw is None:
        return None
    try:
        value = float(raw)
        return max(0.0, value)
    except (TypeError, ValueError):
        return None


class OpenAICompatibleClient:
    """OpenAI-compatible chat-completions client (used for Gemini and Ollama)."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 30.0,
        *,
        provider: str = "openai_compatible",
        http_client: Any = None,
    ) -> None:
        self.base_url = base_url
        self.model = model
        self.timeout = timeout
        self.provider = provider
        self._configured = bool(base_url and model and api_key)
        self._client = openai.AsyncOpenAI(
            base_url=base_url or "https://example.invalid/v1",
            api_key=api_key or "unconfigured",
            timeout=timeout,
            max_retries=0,
            http_client=http_client,
        )

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: str = "required",
    ) -> ModelReply:
        if not self._configured:
            raise LlmCallError(
                f"{self.provider} is not configured", status_code=None, retryable=False
            )
        started = time.perf_counter()
        choice_to_send: Any = tool_choice if tools else "none"
        try:
            response = await self._create_completion(messages, tools, choice_to_send)
        except openai.APIStatusError as exc:
            if (
                exc.status_code == 400
                and choice_to_send == "required"
                and "tool_choice" in str(exc).lower()
            ):
                try:
                    response = await self._create_completion(messages, tools, "auto")
                except openai.APIStatusError as exc2:
                    raise self._wrap_status_error(exc2) from exc2
                except (openai.APITimeoutError, openai.APIConnectionError, TimeoutError) as exc2:
                    raise LlmCallError(
                        f"{self.provider} timeout/connection error: {type(exc2).__name__}",
                        retryable=True,
                    ) from exc2
            else:
                raise self._wrap_status_error(exc) from exc
        except (openai.APITimeoutError, openai.APIConnectionError, TimeoutError) as exc:
            raise LlmCallError(
                f"{self.provider} timeout/connection error: {type(exc).__name__}",
                retryable=True,
            ) from exc

        latency_ms = round((time.perf_counter() - started) * 1000)
        message = response.choices[0].message
        tool_calls = [
            ToolCall(
                id=tc.id,
                name=tc.function.name,
                arguments_json=tc.function.arguments or "{}",
            )
            for tc in (message.tool_calls or [])
        ]
        usage = response.usage
        return ModelReply(
            text=message.content,
            tool_calls=tool_calls,
            model=response.model or self.model,
            provider=self.provider,
            tokens_in=usage.prompt_tokens if usage else 0,
            tokens_out=usage.completion_tokens if usage else 0,
            latency_ms=latency_ms,
        )

    async def _create_completion(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: Any,
    ) -> Any:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = tool_choice
        return await self._client.chat.completions.create(**kwargs)

    def _wrap_status_error(self, exc: openai.APIStatusError) -> LlmCallError:
        status = exc.status_code
        retryable = status == 429 or (500 <= status < 600)
        retry_after = _parse_retry_after(getattr(exc.response, "headers", None))
        return LlmCallError(
            f"{self.provider} HTTP {status}",
            status_code=status,
            retryable=retryable,
            retry_after=retry_after,
        )


class CircuitBreaker:
    """Opens for 5 minutes after repeated 429s or when daily token budget is spent."""

    def __init__(self, *, threshold_429: int = 3, open_seconds: float = 300.0) -> None:
        self.threshold_429 = threshold_429
        self.open_seconds = open_seconds
        self._consecutive_429 = 0
        self._open_until: float = 0.0
        self.reason: str | None = None

    def is_open(self) -> bool:
        if self._open_until <= 0.0:
            return False
        if time.monotonic() >= self._open_until:
            self._open_until = 0.0
            self._consecutive_429 = 0
            self.reason = None
            return False
        return True

    def open(self, reason: str) -> None:
        self._open_until = time.monotonic() + self.open_seconds
        self.reason = reason

    def record_success(self) -> None:
        self._consecutive_429 = 0

    def record_429(self) -> None:
        self._consecutive_429 += 1
        if self._consecutive_429 >= self.threshold_429:
            self.open("repeated_429_rate_limits")


_primary_circuit = CircuitBreaker()


def get_primary_circuit() -> CircuitBreaker:
    return _primary_circuit


class ResilientModel:
    """Calls primary with exponential backoff + jitter on 429/5xx/timeout, then fallback once."""

    def __init__(
        self,
        primary: ModelClient,
        fallback: ModelClient | None = None,
        *,
        max_retries: int = 2,
        base_delay: float = 0.5,
        sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
        primary_name: str = "primary",
        fallback_name: str = "fallback",
    ) -> None:
        self.primary = primary
        self.fallback = fallback
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.sleep_fn = sleep_fn
        self.primary_name = primary_name
        self.fallback_name = fallback_name

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: str = "required",
    ) -> ModelReply:
        last_error: Exception | None = None
        if _primary_circuit.is_open():
            logger.warning(
                "llm circuit open, skipping primary",
                extra={"provider": self.primary_name, "reason": _primary_circuit.reason},
            )
            last_error = LlmCallError(
                f"Circuit open: {_primary_circuit.reason}", status_code=429, retryable=True
            )
        else:
            for attempt in range(self.max_retries + 1):
                started = time.perf_counter()
                try:
                    reply = await self.primary.complete(messages, tools, tool_choice)
                    _primary_circuit.record_success()
                    logger.info(
                        "llm attempt",
                        extra={
                            "provider": self.primary_name,
                            "status": 200,
                            "latency_ms": reply.latency_ms
                            or round((time.perf_counter() - started) * 1000),
                            "attempt": attempt + 1,
                        },
                    )
                    return reply
                except LlmCallError as exc:
                    if exc.status_code == 429:
                        _primary_circuit.record_429()
                    latency_ms = round((time.perf_counter() - started) * 1000)
                    logger.warning(
                        "llm attempt failed",
                        extra={
                            "provider": self.primary_name,
                            "status": exc.status_code or "timeout",
                            "latency_ms": latency_ms,
                            "attempt": attempt + 1,
                            "retryable": exc.retryable,
                        },
                    )
                    last_error = exc
                    if (
                        not exc.retryable
                        or attempt >= self.max_retries
                        or _primary_circuit.is_open()
                    ):
                        break
                    delay = (
                        exc.retry_after
                        if exc.retry_after is not None
                        else self.base_delay * (2**attempt) + random.uniform(0.0, 0.25)  # noqa: S311
                    )
                    await self.sleep_fn(delay)
                except Exception as exc:
                    latency_ms = round((time.perf_counter() - started) * 1000)
                    logger.warning(
                        "llm attempt failed",
                        extra={
                            "provider": self.primary_name,
                            "status": "error",
                            "latency_ms": latency_ms,
                            "attempt": attempt + 1,
                        },
                    )
                    last_error = exc
                    break

        if self.fallback is not None:
            started = time.perf_counter()
            try:
                reply = await self.fallback.complete(messages, tools, tool_choice)
                logger.info(
                    "llm fallback attempt",
                    extra={
                        "provider": self.fallback_name,
                        "status": 200,
                        "latency_ms": reply.latency_ms
                        or round((time.perf_counter() - started) * 1000),
                    },
                )
                return reply
            except Exception as exc:
                latency_ms = round((time.perf_counter() - started) * 1000)
                logger.warning(
                    "llm fallback failed",
                    extra={
                        "provider": self.fallback_name,
                        "status": getattr(exc, "status_code", "error"),
                        "latency_ms": latency_ms,
                    },
                )
                last_error = exc

        raise ModelUnavailable(f"All model providers unavailable: {last_error}") from last_error


class ScriptedModel:
    """TEST AND DEMO ONLY: replays pre-scripted ModelReply items from a queue.

    Raises RuntimeError if the queue is exhausted so tests fail loudly.
    """

    def __init__(self, replies: Sequence[ModelReply | Exception]) -> None:
        self._queue: deque[ModelReply | Exception] = deque(replies)

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: str = "required",
    ) -> ModelReply:
        if not self._queue:
            raise RuntimeError("ScriptedModel queue exhausted (test/demo mode)")
        item = self._queue.popleft()
        if isinstance(item, Exception):
            raise item
        return item


# Global scripted queue for `LLM_PROVIDER=scripted` test/demo runs.
_scripted_queue: deque[ModelReply | Exception] = deque()


def load_scripted_replies(replies: Sequence[ModelReply | Exception]) -> None:
    """TEST AND DEMO ONLY: load replies for ``LLM_PROVIDER=scripted``."""
    _scripted_queue.clear()
    _scripted_queue.extend(replies)


def clear_scripted_replies() -> None:
    """TEST AND DEMO ONLY: clear any queued scripted replies."""
    _scripted_queue.clear()


def _load_scenario_replies(scenario: str) -> list[ModelReply]:
    import json
    from pathlib import Path

    path = Path(__file__).resolve().parent / "scenarios" / f"{scenario}.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [
        ModelReply(
            text=r.get("text"),
            tool_calls=[
                ToolCall(
                    id=tc["id"],
                    name=tc["name"],
                    arguments_json=tc["arguments_json"],
                )
                for tc in r.get("tool_calls", [])
            ],
            provider="scripted",
            model=f"scenario:{scenario}",
        )
        for r in data.get("replies", [])
    ]


class _GlobalScriptedModel:
    """TEST AND DEMO ONLY: reads from the process-wide scripted queue or scenario file."""

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: str = "required",
    ) -> ModelReply:
        if not _scripted_queue:
            scenario = get_settings().scripted_scenario.strip()
            if scenario:
                replies = _load_scenario_replies(scenario)
                if replies:
                    load_scripted_replies(replies)
        if not _scripted_queue:
            raise RuntimeError("ScriptedModel queue exhausted (LLM_PROVIDER=scripted test/demo)")
        item = _scripted_queue.popleft()
        if isinstance(item, Exception):
            raise item
        return item


def get_model() -> ModelClient:
    """Build the configured ModelClient from application settings."""
    settings = get_settings()
    if settings.llm_provider == "scripted":
        return _GlobalScriptedModel()
    if settings.llm_provider == "ollama":
        primary = OpenAICompatibleClient(
            base_url=settings.llm_fallback_base_url,
            api_key="ollama",
            model=settings.llm_model or settings.llm_fallback_model,
            timeout=settings.llm_timeout_seconds,
            provider="ollama",
        )
        return ResilientModel(
            primary=primary,
            fallback=None,
            max_retries=settings.llm_max_retries,
            primary_name="ollama",
        )
    primary = OpenAICompatibleClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key.get_secret_value(),
        model=settings.llm_model,
        timeout=settings.llm_timeout_seconds,
        provider="gemini",
    )
    fallback = OpenAICompatibleClient(
        base_url=settings.llm_fallback_base_url,
        api_key="ollama",
        model=settings.llm_fallback_model,
        timeout=settings.llm_timeout_seconds,
        provider="ollama",
    )
    return ResilientModel(
        primary=primary,
        fallback=fallback,
        max_retries=settings.llm_max_retries,
        primary_name="gemini",
        fallback_name="ollama",
    )
