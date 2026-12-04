# Changelog

All notable changes to Milaap are recorded here. Versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased] - Shared kernel

Groundwork for Iterations 2 and 3, built in parallel against [docs/CONTRACT.md](docs/CONTRACT.md).

### Added

- Staff accounts with roles (admin, coordinator, volunteer): argon2id passwords, JWT access
  tokens, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, `require_roles` dependency.
  Wrong email and wrong password give identical answers; disabled accounts are refused.
- Relief camps (`GET /api/v1/camps`) and an append-only audit log; logins are audited.
- Encryption at rest (`encrypt_text`/`decrypt_text`, Fernet) and keyed hashing for phone
  lookups (`keyed_hash`).
- New required settings `JWT_SECRET`, `DATA_ENCRYPTION_KEY`, `PHONE_HASH_KEY` (startup fails
  on missing or placeholder values), plus `JWT_EXPIRE_MINUTES` and `RECORD_RETENTION_DAYS`.
- Migration `0002_kernel`: enums `user_role`, `person_sex`, `audit_actor_type`; tables
  `camps`, `users`, `audit_log`.
- `python -m scripts.create_user` to create or reset accounts without putting passwords on the
  command line.
- Automatic registration of API routers, database models and frontend feature routes.
- Frontend sign-in, session handling (expired sessions return to sign-in), role guards, an app
  shell with role-filtered navigation that works at 360 px, and a UI kit (buttons, form fields,
  cards, status chips, empty/error/loading states, accessible dialogs, pagination, Urdu text).
- Shared test helpers: `db_session`, `clean_db` and object factories for the backend;
  `renderWithProviders`, `renderApp` and `mockFetch` for the frontend; Playwright global setup
  that creates an admin through the CLI.
- Coverage reports for both suites (`pytest --cov`, `vitest --coverage`).

### Changed

- The start page now requires sign-in and shows a welcome card with the live system status.
  The not-found page appears inside the signed-in layout.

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
