# Iteration 2 — Camps, staff and found-person registry

## What was built

- Admin-only camp and staff management, including role/camp assignment, activation and password
  resets.
- Found-person registration, camp-scoped volunteer access, search across Roman/Urdu name
  variants, editing, status transitions and retention dates.
- Encrypted private facts whose answers are accepted only in request bodies and never returned.
- Responsive Found People list, registration and detail pages plus an Admin camps/users area.

## API

- `GET/POST /users`, `PATCH /users/{id}`, `POST /users/{id}/reset-password`
- `GET/POST /camps`, `PATCH /camps/{id}`
- `GET/POST /found-persons`, `GET/PATCH /found-persons/{id}`
- `POST /found-persons/{id}/status`, `POST/DELETE /found-persons/{id}/facts`
- `GET /found-persons/fact-topics`

## Database and privacy

Migration `0003_registry` creates `found_persons`, `private_facts`, `found_status`, the
concurrency-safe `FP-…` sequence/function, and search indexes. Private answers use Fernet
encryption plus a keyed comparison hash. Audit details never contain answers.

## Seed

Set `SEED_PASSWORD` to at least 12 characters, then run:

```bash
python -m scripts.seed_registry
```

The seed is idempotent and creates clearly synthetic camps, staff, found people and fact
answers, including the Ali demo record.

## Frontend

Routes are `/found`, `/found/new`, `/found/:id`, and admin-only `/admin`. Search and filters
are URL-synchronised; volunteers do not receive an all-camps filter. Private answers use masked
inputs and disappear after submission. The detail page displays fact topics only.

## Verification

Backend lint, formatting and strict typing pass, as do all 107 pure name-service tests. The
repository includes database-backed registry tests for permissions, privacy, concurrency,
migration and seed behavior. The frontend has 67 passing Vitest tests across 9 files,
including 9 registry/admin scenarios. Type checking, linting, formatting and the production
build pass. Playwright discovers all 8 E2E scenarios, including the registry workflow.
Database-backed pytest, coverage and live Playwright runs still require configured Neon URLs
and the local test services; no Neon branch was migrated from this checkout.

## AI integration

No AI runs in this iteration. `services/names.py` produces normalised, transliterated and
phonetic variants for a later matcher.

## Known limitations

- The full Neon-backed suite cannot run without `backend/.env`/`TEST_DATABASE_URL`.
- Manual desktop and 360-pixel checks should be repeated with seeded data before release.
