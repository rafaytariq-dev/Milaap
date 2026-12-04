# 0001: Model provider

- Status: accepted
- Date: 2026-12-05

## Context

Milaap needs a language model for two agents (Intake and Verification, from Iteration 3). The
team's laptops have 4 GB GPUs, there is no budget for paid APIs, and the demo may run where the
internet is unreliable. Tests must not depend on any model.

## Decision

1. **Primary: Gemini API free tier**, called through its OpenAI-compatible endpoint
   (`https://generativelanguage.googleapis.com/v1beta/openai/`). A key is free from Google AI
   Studio. Using the OpenAI-compatible endpoint means one client library and request shape for
   both providers.
2. **Fallback: `qwen2.5:3b` on Ollama** (`http://localhost:11434/v1`, also OpenAI-compatible).
   It is a 1.9 GB download and fits a 4 GB GPU. `qwen2.5:7b` would be noticeably better but
   does not fit in 4 GB of VRAM, so it would run mostly on CPU and be too slow for a live demo.
3. **`scripted` provider for tests**: returns predetermined outputs, needs no network, and makes
   agent tests deterministic.

A Google AI Pro subscription was considered: it covers the Gemini app, not API calls, so it
does not help here.

## Consequences

- Settings: `LLM_PROVIDER` (`gemini` | `ollama` | `scripted`), `LLM_BASE_URL`, `LLM_MODEL`,
  `LLM_API_KEY`, `LLM_FALLBACK_BASE_URL`, `LLM_FALLBACK_MODEL`, `LLM_TIMEOUT_SECONDS`.
- The health endpoint reports whether the model is configured, without calling it.
- **Privacy trade-off:** prompts sent to the Gemini free tier may be used by Google to improve
  its products. Milaap therefore uses **only synthetic data** with the free tier; no real
  family's information is sent to it. A real deployment would need a paid tier with data-use
  guarantees, or the local model.
- Free-tier rate limits apply; the Ollama fallback covers outages and offline venues, at lower
  quality.
