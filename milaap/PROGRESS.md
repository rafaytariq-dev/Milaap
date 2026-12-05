# Progress

> **CODE FREEZE (Iteration 8 QA):** From now on, only fixes for demo blockers or deployment are allowed on `main`.

## Iteration 1: project foundation (v0.1.0)

- [x] Repository structure, `.gitignore`, README, CHANGELOG, decision records
- [x] Backend settings, JSON logging with request IDs, single error envelope
- [x] Neon URL normalisation (`app/db/url.py`) shared by the app and Alembic
- [x] Async engine and session dependency; Alembic (async) with `0001_enable_extensions`
- [x] `GET /api/v1/health` (always 200; `degraded` when the database is down)
- [x] Frontend tooling (Vite, strict TypeScript, Tailwind v4, ESLint, Prettier, Vitest, Playwright)
- [x] API client, health query, system-status card, start and not-found pages
- [x] Backend static checks: ruff, ruff format, mypy (strict)
- [x] Neon `main` migrated to `0001 (head)` (`neondb`, direct connection)
- [x] Backend suite: 35 passed against Neon (14 URL unit + 21 foundation), also in a fresh venv
- [x] Frontend checks: typecheck, lint, format, 11 unit/component tests, production build
- [x] End-to-end: 2 passed against live Uvicorn + Vite + Neon
- [x] Manual check at 1280 px and 360 px: "API healthy" with real database latency

### Known deviation: test database

There is no Neon `test` branch yet. Tests run against a separate database, `milaap_test`, on the
`main` branch's compute (`TEST_DATABASE_URL=.../milaap_test`). It is fully isolated from the
`neondb` dev data, and the guard still refuses to run if the two URLs match. To switch to a real
branch: create `test` from `main` in the Neon console, paste its direct URL into
`TEST_DATABASE_URL`, and run `pytest -q` (the suite migrates it automatically).

## Shared kernel (before Iterations 2 and 3)

- [x] Dependencies: `pyjwt`, `argon2-cffi`, `cryptography`, `pytest-cov`; `zod`,
  `react-hook-form`, `@hookform/resolvers`, `@vitest/coverage-v8` (both lockfiles committed)
- [x] Settings for JWT, encryption, phone hashing and retention, refusing placeholder secrets
- [x] `security.py`, `deps.py` (`get_current_user`, `require_roles`), `record_audit`
- [x] Migration `0002_kernel` (enums, `camps`, `users`, `audit_log`); Neon `main` migrated
- [x] `/auth/login`, `/auth/me`, `GET /camps`; CLI `scripts.create_user`
- [x] Router, model and frontend-route auto-discovery
- [x] Frontend auth, guards, app shell, UI kit, feature registry, test helpers
- [x] `docs/CONTRACT.md`
- [ ] Neon branches `dev-a`, `test-a`, `dev-b`, `test-b` created from `main` (Neon console)

## API integration checklist

| Endpoint | Backend | Frontend | Tested end to end |
| --- | --- | --- | --- |
| `GET /api/v1/health` | Done | Done (`SystemStatus`) | Yes: Playwright + manual, healthy and degraded |
| `POST /api/v1/auth/login` | Done | Done (`LoginPage`) | Yes: Playwright (success, wrong password) |
| `GET /api/v1/auth/me` | Done | Done (`AuthProvider`) | Backend + unit tests (stored token loads the user) |
| `GET /api/v1/camps` | Done | Used from Iteration 2 | Backend tests |

## Iteration 5 & 6 (v0.5.0, v0.6.0)

- [x] Migration `0007_verification` (`verifications`, `approvals`, `reunifications`) applied to Neon `main`
- [x] Verification Agent, leak check (`check_question_leak`), deterministic grading (`grade_claim`), expiry (`verify.expire`)
- [x] Coordinator approvals, under-5 two-coordinator rule, deterministic action executor, camp desk handover
- [x] Frontend `/approvals`, `/matches/:id`, Case verification timeline, Handover banner, 7-lane Desk
- [x] Invariants (`check_invariants`), `privacy.purge`, rate limits, security headers, prod checks, circuit breaker
- [x] `/admin` System tab, `demo_reset.py`, `SCRIPTED_SCENARIO=demo`, `export_run_log.py`, `/about` page, `React.lazy`
- [ ] Manual end-to-end verification with real Gemini & SMS gateway (`docs/demo-checklist.md`)
