# Milaap

Milaap helps reunite families separated by floods in Pakistan. Families send missing-person
reports by plain SMS from basic phones. An **Intake Agent** turns each message into a structured
report; a deterministic **matcher** compares it with people registered as found at relief camps;
a **Verification Agent** asks the family a private question built from facts only the camp
knows; and a camp **coordinator** approves or rejects each match before the system sends the
reunification SMS. Every agent step is logged and streamed live to the case page.

**Current state: Iteration 1 plus the shared kernel.** The API, database, migrations, error
handling and logging are in place, plus staff sign-in with roles (admin, coordinator,
volunteer), camps, encryption helpers, an audit log, the UI kit and automatic registration of
backend routers and frontend pages. The found-person registry (Iteration 2) and SMS intake
(Iteration 3) are being built in parallel against [docs/CONTRACT.md](docs/CONTRACT.md).

## Stack

| Layer | Choice |
| --- | --- |
| Frontend | React 19, Vite, TypeScript (strict), Tailwind CSS v4, React Router (data router), TanStack Query |
| Backend | Python 3.12+, FastAPI, Pydantic v2, pydantic-settings, Uvicorn |
| Database | Neon serverless PostgreSQL (Free plan), SQLAlchemy 2 (async) + asyncpg, Alembic |
| Backend quality | pytest, pytest-asyncio, httpx, ruff, mypy (strict) |
| Frontend quality | Vitest, jsdom, Testing Library, Playwright, ESLint, Prettier |
| Language model | Gemini API free tier (OpenAI-compatible endpoint); `qwen2.5:3b` on Ollama as fallback; `scripted` provider for tests. Configured only, not called yet. |

Design decisions: [docs/decisions/](docs/decisions/).

## Prerequisites

- Python 3.12 or newer
- Node.js 20 or newer (tested with Node 24)
- A free Neon account (no card required)

## 1. Neon setup

1. Sign in at [console.neon.tech](https://console.neon.tech) and create a project with
   **Postgres 16 or newer**, in the region closest to Pakistan that Neon offers (for example
   AWS Asia Pacific, Singapore).
2. Open **Branches** and create a second branch named **`test`** from `main`.
   `main` is for development and the demo; `test` is used only by the automated tests.
3. For **each** branch, click **Connect**, choose that branch, keep
   **Connection pooling off**, and copy the connection string. It looks like
   `postgresql://neondb_owner:...@ep-xxx.region.aws.neon.tech/neondb?sslmode=require&channel_binding=require`.
   Paste it **unchanged**: the app removes `sslmode`/`channel_binding` itself and verifies TLS.
   - `main` branch → `DATABASE_URL`
   - `test` branch → `TEST_DATABASE_URL`
4. Do **not** create extensions in the Neon SQL editor. The migrations create `pg_trgm` with the
   app's own role, so they can also drop it on downgrade.

Use the **direct** string (host without `-pooler`). Migrations refuse a pooled URL; the app
accepts one but disables prepared-statement caches and connection pooling for it.

### Neon Free plan limits

- 100 CU-hours of compute per project per month
- 1 GB storage per project
- Computes scale to zero after 5 minutes idle; the next query wakes them in a few hundred
  milliseconds, so the first health check after a pause is slower
- No credit card required

## 2. Backend

macOS / Linux:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env            # then paste your two Neon URLs and the three secrets into .env
alembic upgrade head                               # Neon main branch (DATABASE_URL)
alembic -x "url=<paste the test branch URL>" upgrade head  # Neon test branch
uvicorn app.main:app --reload --port 8000
```

Windows (PowerShell):

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy .env.example .env          # then paste your two Neon URLs and the three secrets into .env
alembic upgrade head                                     # Neon main branch (DATABASE_URL)
alembic -x "url=<paste the test branch URL>" upgrade head  # Neon test branch
uvicorn app.main:app --reload --port 8000
```

### Secrets and the first account

The API refuses to start until `JWT_SECRET`, `DATA_ENCRYPTION_KEY` and `PHONE_HASH_KEY` in
`backend/.env` hold real values (placeholders such as `change-me` are rejected). Generate them:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"                       # JWT_SECRET, PHONE_HASH_KEY
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # DATA_ENCRYPTION_KEY
```

Keep `DATA_ENCRYPTION_KEY` safe: losing or changing it makes encrypted phone numbers and
private-fact answers unreadable.

Create the first admin (the password is asked for twice and never accepted as an argument):

```bash
python -m scripts.create_user --email admin@example.org --name "Your Name" --role admin
```

Volunteers also need `--camp-id <uuid>`. `--update` resets an existing account's details and
password.

If PowerShell refuses to run `Activate.ps1`, run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or call the tools directly, e.g.
`.\.venv\Scripts\uvicorn app.main:app --reload --port 8000`.

The test suite also migrates the `test` branch automatically at the start of every run.

The API is at <http://localhost:8000/api/v1/health>; interactive docs at
<http://localhost:8000/api/v1/docs>.

## 3. Frontend

Same commands on Windows, macOS and Linux:

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The Vite dev server proxies `/api` to `http://localhost:8000`
(override with the `VITE_DEV_API_TARGET` environment variable). `VITE_API_BASE_URL` changes the
API base path used by the browser (default `/api/v1`).

## 4. Language model (configured only in this iteration)

- **Primary: Gemini API free tier.** Create a free key at
  [Google AI Studio](https://aistudio.google.com/apikey) and set `LLM_PROVIDER=gemini`,
  `LLM_MODEL` (e.g. `gemini-2.5-flash`) and `LLM_API_KEY` in `backend/.env`. A Google AI Pro
  subscription does **not** include API calls.
- **Offline fallback: Ollama.** Install [Ollama](https://ollama.com), run
  `ollama pull qwen2.5:3b` (1.9 GB, fits a 4 GB GPU), and set `LLM_PROVIDER=ollama`,
  `LLM_MODEL=qwen2.5:3b`, `LLM_BASE_URL=http://localhost:11434/v1`.
- **Tests** use `LLM_PROVIDER=scripted`, which needs no network.

The health endpoint reports whether a model is configured; it never calls the model.

## 5. Tests and quality checks

Backend tests run against the real Neon **`test`** branch. They stop immediately if
`TEST_DATABASE_URL` is missing or identical to `DATABASE_URL`, so they can never touch `main`.

Backend (from `backend/`, venv active; identical on Windows):

```bash
ruff check .
ruff format --check .
mypy app
pytest -q --cov=app --cov-report=term-missing
```

Frontend (from `frontend/`; identical on Windows):

```bash
npm run typecheck
npm run lint
npm run format:check
npm test -- --coverage
npm run build
npx playwright install chromium   # once
npm run test:e2e
```

`npm run test:e2e` starts Uvicorn (using `backend/.venv`, or `BACKEND_PYTHON` if set) and the
Vite dev server, or reuses them if they are already running. Its global setup creates (or
resets) the account `e2e-admin@milaap.test` in the `DATABASE_URL` database with a new random
password on every run. If Playwright cannot download its
browser, point it at an installed Chrome:

- macOS / Linux: `PLAYWRIGHT_CHROME_PATH="/path/to/chrome" npm run test:e2e`
- Windows (PowerShell):
  `$env:PLAYWRIGHT_CHROME_PATH="C:\Program Files\Google\Chrome\Application\chrome.exe"; npm run test:e2e`

### Makefile (optional convenience)

On macOS/Linux, `make install`, `make migrate`, `make backend`, `make frontend`, `make check`
and `make e2e` wrap the commands above. Every command also works without `make`.

## Offline fallback (venue internet fails)

Any local PostgreSQL 16+ works. Create two databases and change the two URLs in
`backend/.env`:

```bash
createdb milaap
createdb milaap_test
```

```dotenv
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/milaap
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/milaap_test
```

On Windows, use the PostgreSQL installer from postgresql.org and run the same `createdb`
commands from its `bin` folder (or create the databases in pgAdmin). Then run the migrations as
in step 2. A local URL without `sslmode` connects without TLS.

## Repository layout

```text
backend/    FastAPI app, Alembic migrations, pytest suite
frontend/   React app, Vitest and Playwright suites
docs/       Shared contract (CONTRACT.md), decision records, iteration notes
```

See [PROGRESS.md](PROGRESS.md) for iteration status and [CHANGELOG.md](CHANGELOG.md) for
releases.

## Demo Reset, Offline Backup & Run-Log Export

- **Reset & seed demo database:**
  ```bash
  cd backend
  SEED_PASSWORD=demo-seed-password-1234 python scripts/demo_reset.py --confirm-reset <db-host>
  ```
  (Pass `--allow-main` if targeting the Neon `main` branch.)
- **Demo timing profile:** See `backend/.env.example` (`INTAKE_DEBOUNCE_SECONDS=2`).
- **Offline backup demo:** Set `LLM_PROVIDER=scripted` and `SCRIPTED_SCENARIO=demo` in `backend/.env`. The UI displays `"Scripted demo model — not live AI"` on Agent Activity and `/admin` System tab.
- **Export case run log:**
  ```bash
  cd backend
  python scripts/export_run_log.py --case MLP-0001 --out run_log.md
  ```
  Coordinators and admins can also click **Download run log** on any Case page.
