# 0002: Neon serverless PostgreSQL

- Status: accepted
- Date: 2026-12-05

## Context

Milaap needs PostgreSQL (with `pg_trgm` for fuzzy name matching) that is reachable both from
the team's Windows laptops and from a deployed copy of the demo, costs nothing, and needs no
credit card. Tests need a database that is isolated from development data.

## Decision

Use **Neon** serverless PostgreSQL on the Free plan.

- **Free managed Postgres, reachable from anywhere.** The laptops and a deployed copy use the
  same database over TLS; no one has to run a local server. No card is required, and
  `pg_trgm` is supported.
- **Branches as isolated databases.** The `main` branch holds development and demo data; a
  `test` branch (created from `main`) is used only by the automated tests. The test suite
  refuses to start if `TEST_DATABASE_URL` is missing or equal to `DATABASE_URL`.
- **Direct, not pooled, connections.** Neon's pooled endpoint (`-pooler` in the host) is
  PgBouncer in transaction mode, which breaks asyncpg's prepared-statement cache
  (`DuplicatePreparedStatementError`). The team uses the direct string. If a pooled string is
  supplied anyway, the app sets `statement_cache_size=0` and `prepared_statement_cache_size=0`
  and uses `NullPool`. Alembic refuses pooled URLs outright.
- **URLs pasted unchanged.** Neon's strings include `sslmode=require&channel_binding=require`,
  which asyncpg rejects. `app/db/url.py` normalises the URL for both the app and Alembic: it
  removes those parameters, enables a verifying SSL context for Neon hosts or verifying
  `sslmode`s, and sets a 10 s connect timeout.
- **Extensions are created by migrations**, by the app's own role, so `alembic downgrade` can
  drop them.

## Consequences

- **Scale-to-zero cold starts.** Free computes suspend after 5 minutes idle and wake on the next
  query in a few hundred milliseconds. The engine uses `pool_pre_ping=True` and
  `pool_recycle=300` so it never reuses a connection across a suspend, and the 10 s connect
  timeout makes a bad URL fail fast. The first health check after idle is slower.
- **Free-plan limits:** 100 CU-hours of compute per project per month, 1 GB storage per project.
  Ample for a hackathon; the always-on health polling only runs while the start page is open.
- **Fallback:** if the venue internet fails, any local PostgreSQL 16+ works by changing
  `DATABASE_URL` and `TEST_DATABASE_URL`; a local URL without `sslmode` connects without TLS.
