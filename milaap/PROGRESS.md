# Progress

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

## API integration checklist

| Endpoint | Backend | Frontend | Tested end to end |
| --- | --- | --- | --- |
| `GET /api/v1/health` | Done | Done (`SystemStatus`) | Yes: Playwright + manual, healthy and degraded |
