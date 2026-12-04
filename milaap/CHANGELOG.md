# Changelog

All notable changes to Milaap are recorded here. Versions follow [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-05

Iteration 1: project foundation.

### Added

- FastAPI backend with an app factory, typed settings (pydantic-settings), JSON-line logging
  tagged with a request ID, and one error envelope for every failure.
- `GET /api/v1/health`: API, database (with latency), language-model and SMS-gateway status.
  Always answers 200; reports `degraded` when the database is unreachable.
- Async SQLAlchemy engine for Neon serverless PostgreSQL. Connection strings pasted unchanged
  from the Neon console work for the app and Alembic; pooled URLs are handled safely.
- Alembic (async) with migration `0001` enabling `pg_trgm`.
- React start page showing live system health, with loading, error-with-retry and degraded
  states, and a not-found page.
- Backend tests against the Neon `test` branch (guarded so they never touch `main`), frontend
  unit and component tests, and a Playwright end-to-end smoke test.
- Architecture decision records for the model provider and the Neon database.

### Fixed

- Pinned `opentelemetry-api<1.46`: FastAPI 0.165's built-in telemetry crashed every request with
  opentelemetry-api 1.46.
