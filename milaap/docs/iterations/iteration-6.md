# Iteration 6 — Full Integration, Hardening & Demo Readiness

## Summary

Iteration 6 hardens Milaap for live demo and production operation without adding extraneous product features.

## Key Changes

- **Integration & Invariants (`app/services/invariants.py`):**
  - Verified the inbound SMS routing matrix across all 11 `CaseStatus` values (plus `STOP`/`BAND`).
  - Added `check_invariants(session)` / `assert_invariants(session)` and test-only `GET /api/v1/admin/invariants` (`APP_ENV=test`).
- **Data Lifecycle & Privacy (`app/services/privacy.py`):**
  - Daily `privacy.purge` job (plus manual **Run now** for admins) scrubs PII from expired `MissingReport` and `FoundPerson` records, replaces message bodies with `[deleted]`, deletes `PrivateFact` rows, replaces agent step payloads with `{"purged": true}`, and scrubs `Contact` phone data while keeping anonymous audit counts.
- **Security & Reliability Hardening (`app/core/rate_limit.py`, `app/main.py`, `app/core/config.py`, `app/agents/llm.py`, `app/agents/runtime.py`):**
  - Per-process in-memory token-bucket rate limits on `/auth/login` (5/min per IP & email), `/webhooks/sms` (120/min), `/test-phone/inbound` (30/min), `/matches/{id}/decision` (20/min per user), and `/reunifications/{id}/complete` (20/min per user), returning 429 `rate_limited` with `Retry-After`.
  - Security headers (`X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `Cache-Control: no-store` on authenticated responses) and body size limits (64 KB default, 16 KB webhook).
  - Strict `APP_ENV=production` startup checks for CORS `*`, placeholder secrets, test page, and scripted model flags.
  - 5-minute `CircuitBreaker` on repeated 429s or exhausted `LLM_DAILY_TOKEN_BUDGET`, plus `LLM_MAX_RUNS_PER_CASE_PER_HOUR` cap.
  - Worker heartbeat & job counts exposed in `GET /api/v1/health`.
- **Operations (`/admin` System tab & `app/api/v1/admin.py`):**
  - `GET /api/v1/admin/system`, `POST /api/v1/admin/jobs/{id}/retry`, `POST /api/v1/admin/purge`.
- **Demo Readiness (`scripts/demo_reset.py`, `app/agents/scenarios/demo.json`, `scripts/export_run_log.py`, `GET /api/v1/cases/{id}/run-log.md`):**
  - Safe `--confirm-reset` demo database reset/seed script (3 camps, 6 staff, 30 found persons including Ali, 8 historic cases).
  - Offline `SCRIPTED_SCENARIO=demo` with visible **"Scripted demo model — not live AI"** badge.
  - Privacy-safe Markdown run-log export from CLI and Case page.
- **Product Polish:**
  - Public `/about` page (linked from `/login`) with flow diagram and privacy notice.
  - Route-level code splitting with `React.lazy` and `Suspense`, plus `Asia/Karachi` date formatting helper.
