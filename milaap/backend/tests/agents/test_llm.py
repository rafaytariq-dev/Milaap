"""Tests for LLM client, ResilientModel retries/fallback and ScriptedModel."""

import httpx2
import openai
import pytest

from app.agents.llm import (
    LlmCallError,
    ModelReply,
    ModelUnavailable,
    OpenAICompatibleClient,
    ResilientModel,
    ScriptedModel,
    ToolCall,
    get_model,
    load_scripted_replies,
)


class _FakeModel:
    def __init__(self, outcomes: list[ModelReply | Exception]) -> None:
        self.outcomes = list(outcomes)
        self.calls = 0

    async def complete(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]],
        tool_choice: str = "required",
    ) -> ModelReply:
        self.calls += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


async def test_resilient_model_retries_429_respects_retry_after_and_5xx() -> None:
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    primary = _FakeModel(
        [
            LlmCallError("rate limited", status_code=429, retryable=True, retry_after=3.5),
            LlmCallError("server error", status_code=503, retryable=True, retry_after=None),
            ModelReply(text="ok", model="gemini-2.5-flash", provider="gemini"),
        ]
    )
    model = ResilientModel(primary, max_retries=2, base_delay=0.5, sleep_fn=fake_sleep)
    reply = await model.complete([{"role": "user", "content": "hi"}], [])
    assert reply.text == "ok"
    assert primary.calls == 3
    assert sleeps[0] == 3.5
    assert sleeps[1] >= 1.0


async def test_resilient_model_no_retry_on_400_and_switches_to_fallback() -> None:
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    primary = _FakeModel([LlmCallError("bad request", status_code=400, retryable=False)])
    fallback = _FakeModel([ModelReply(text="from ollama", model="qwen2.5:3b", provider="ollama")])
    model = ResilientModel(primary, fallback=fallback, max_retries=2, sleep_fn=fake_sleep)
    reply = await model.complete([{"role": "user", "content": "hi"}], [])
    assert reply.provider == "ollama"
    assert primary.calls == 1
    assert fallback.calls == 1
    assert sleeps == []


async def test_resilient_model_raises_model_unavailable_when_both_fail() -> None:
    async def fake_sleep(_seconds: float) -> None:
        return None

    primary = _FakeModel([LlmCallError("timeout", retryable=True)] * 3)
    fallback = _FakeModel([LlmCallError("down", status_code=500, retryable=True)])
    model = ResilientModel(primary, fallback=fallback, max_retries=2, sleep_fn=fake_sleep)
    with pytest.raises(ModelUnavailable):
        await model.complete([{"role": "user", "content": "hi"}], [])
    assert primary.calls == 3
    assert fallback.calls == 1


async def test_openai_compatible_client_parses_tool_calls_and_errors() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if "429" in str(request.url):
            return httpx2.Response(429, headers={"Retry-After": "2"}, json={"error": "rate"})
        return httpx2.Response(
            200,
            json={
                "id": "chatcmpl-1",
                "object": "chat.completion",
                "model": "gemini-2.5-flash",
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "record_plan",
                                        "arguments": '{"steps": ["Extract"]}',
                                    },
                                }
                            ],
                        },
                        "finish_reason": "tool_calls",
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    transport = httpx2.MockTransport(handler)
    http_client = openai.DefaultAsyncHttpxClient(transport=transport)
    client = OpenAICompatibleClient(
        base_url="https://example.test/v1",
        api_key="test-key",
        model="gemini-2.5-flash",
        provider="gemini",
        http_client=http_client,
    )
    reply = await client.complete(
        [{"role": "user", "content": "hi"}],
        [{"type": "function", "function": {"name": "record_plan", "parameters": {}}}],
    )
    assert reply.tool_calls == [
        ToolCall(id="call_1", name="record_plan", arguments_json='{"steps": ["Extract"]}')
    ]
    assert reply.tokens_in == 10
    assert reply.tokens_out == 5

    client_429 = OpenAICompatibleClient(
        base_url="https://example.test/429",
        api_key="test-key",
        model="gemini-2.5-flash",
        provider="gemini",
        http_client=http_client,
    )
    with pytest.raises(LlmCallError) as exc_info:
        await client_429.complete([{"role": "user", "content": "hi"}], [])
    assert exc_info.value.status_code == 429
    assert exc_info.value.retry_after == 2.0


async def test_scripted_model_exhaustion_raises_and_get_model_uses_scripted() -> None:
    model = ScriptedModel([ModelReply(text="one")])
    assert (await model.complete([], [])).text == "one"
    with pytest.raises(RuntimeError, match="exhausted"):
        await model.complete([], [])

    load_scripted_replies([ModelReply(text="global", provider="scripted", model="scripted")])
    configured = get_model()
    assert (await configured.complete([], [])).text == "global"
