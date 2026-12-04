# Milaap shared contract (kernel, v0.2.0)

This file is the agreement between the two laptops building Iterations 2 and 3 in parallel.
Everything listed under "Kernel" below exists on `main`. Iterations import it and never edit it.
If a kernel file must change, stop and raise it for the merge.

## 1. Ownership: no file is edited on both laptops

| Area | Kernel (done, on `main`) | Iteration 2 (Laptop A) | Iteration 3 (Laptop B) |
| --- | --- | --- | --- |
| Backend config, security, auth, audit | Writes | Read only | `config.py`: may **add** new settings at the end of the class only |
| `backend/app/models/` | `user.py`, `camp.py`, `audit.py`, `enums.py`, `mixins.py` | `found_person.py`, `private_fact.py` | `contact.py`, `missing_report.py`, `message.py`, `job.py` |
| `backend/app/api/v1/` | `auth.py`, `camps.py` (GET only) | `users.py`, `camps_admin.py`, `found_persons.py` | `cases.py`, `webhooks.py`, `events.py`, `test_phone.py` |
| `backend/app/schemas/` | `common.py`, `auth.py`, `camps.py` | `registry.py` | `intake.py` |
| `backend/app/services/` (and same-named `repositories/`) | `audit.py`, `auth.py` | `users.py`, `camps.py`, `found_persons.py`, `names.py` | `cases.py`, `messaging.py`, `jobs.py`, `event_bus.py`, `phones.py`, `sms_templates.py` |
| `backend/scripts/` | `create_user.py` | `seed_registry.py` | `seed_cases.py` |
| Frontend e2e | `e2e/auth.spec.ts`, `e2e/smoke.spec.ts`, `e2e/backend.ts`, `e2e/global-setup.ts`, `e2e/session.ts` | `e2e/registry.spec.ts` | `e2e/intake.spec.ts` |
| `backend/app/integrations/` | — | — | `sms_gateway.py` |
| `backend/app/worker/` | — | — | everything |
| Migrations | `0002_kernel` | `0003_registry` (revises `0002_kernel`) | `0004_messaging` (revises `0002_kernel`) |
| Backend tests | root `tests/conftest.py`, `tests/factories.py`, `tests/kernel/` | `tests/registry/` | `tests/messaging/` |
| Frontend shared code | `src/api/`, `src/auth/`, `src/components/ui/`, `src/layout/`, `src/features/registry.ts`, `src/test/` | Read only | Read only |
| Frontend features | `src/features/auth/` | `src/features/found/`, `src/features/admin/` | `src/features/cases/`, `src/features/desk/`, `src/features/test-phone/` |
| Docs | `docs/CONTRACT.md` | `docs/iterations/iteration-2.md` | `docs/iterations/iteration-3.md` |
| `backend/.env.example` | Writes | Read only | May append SMS and worker variables |

Nobody touches these until the merge: `README.md`, `CHANGELOG.md`, `PROGRESS.md`,
`pyproject.toml`, `package.json`, both lockfiles, `tests/conftest.py`, `src/components/ui/`,
`vite.config.ts`, `playwright.config.ts`, `eslint.config.js`. **No new dependencies** before
the merge. A UI component an iteration needs and the kit lacks goes in that feature's folder;
the merge may promote it.

Git: Laptop A works on `iter2-registry`, Laptop B on `iter3-intake`. Nobody commits to `main`
until the merge. Neon: Laptop A uses branches `dev-a`/`test-a`, Laptop B `dev-b`/`test-b`
(direct connection strings, pooling off), all created from `main` after `0002_kernel`.

## 2. Backend

### Settings (`app/core/config.py`)

Kernel fields on `Settings` (read with `get_settings()`):

| Field | Type | Default | Notes |
| --- | --- | --- | --- |
| `jwt_secret` | `SecretStr` | required | ≥ 32 characters |
| `jwt_expire_minutes` | `int` | `480` | |
| `data_encryption_key` | `SecretStr` | required | A Fernet key |
| `phone_hash_key` | `SecretStr` | required | ≥ 32 characters |
| `record_retention_days` | `int` | `90` | |

Outside `APP_ENV=test`, startup fails with a message naming each missing or placeholder secret
(`change-me`, `secret`, `your-…`, `<…>`, one repeated character, …). Under `test`, missing
secrets are replaced by random throwaway values. Generation commands are in
`backend/.env.example`.

### Errors (`app/core/errors.py`, from Iteration 1)

```python
class AppError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400, details: Any = None): ...
```

Every failure is `{"error": {"code", "message", "details"}}`. Request validation is 422
`validation_error` with `details: [{"field": "a.b", "message": "..."}]`.

### Security (`app/core/security.py`)

```python
def hash_password(plain: str) -> str                      # argon2id
def verify_password(plain: str, hashed: str) -> bool      # False on mismatch or bad hash
def create_access_token(user_id: uuid.UUID, role: Role) -> str   # HS256; sub, role, iat, exp
def decode_access_token(token: str) -> TokenClaims        # AppError("invalid_token", 401)
class TokenClaims(BaseModel): sub: uuid.UUID; role: Role; exp: datetime; iat: datetime
def encrypt_text(plain: str) -> str                       # Fernet, ASCII output
def decrypt_text(token: str) -> str                       # AppError("decryption_failed", 500)
def keyed_hash(value: str) -> str                         # HMAC-SHA256(phone_hash_key), hex
```

### Database models and enums

- `app/db/base.py`: `Base` (naming convention for constraints).
- `app/models/mixins.py`: `UUIDPrimaryKey` (`id: UUID`, default `uuid4`) and `Timestamps`
  (`created_at`, `updated_at`, timezone-aware, server defaults; `updated_at` refreshes on
  update). Use as `class Thing(UUIDPrimaryKey, Timestamps, Base)`.
- `app/models/enums.py`:
  - `Role(StrEnum)`: `admin`, `coordinator`, `volunteer`. PostgreSQL type `user_role`.
  - `Sex(StrEnum)`: `male`, `female`, `unknown`. PostgreSQL type `person_sex`.
  - `ActorType(StrEnum)`: `user`, `agent`, `system`, `gateway`. Type `audit_actor_type`.
  - Column types that never create the type: `ROLE_TYPE`, `SEX_TYPE`, `ACTOR_TYPE_TYPE`, e.g.
    `sex: Mapped[Sex] = mapped_column(SEX_TYPE, nullable=False)`. In a migration use
    `postgresql.ENUM(name="person_sex", create_type=False)`.
  - Enums for one feature only are defined in that feature's model and migration with a
    domain prefix (`found_`, `case_`, `message_`, `job_`).
- `app/models/camp.py` `Camp` (`camps`): `name` (unique, 120), `district` (120),
  `address_text` (text, nullable).
- `app/models/user.py` `User` (`users`): `email` (unique, 254, lowercase), `password_hash`,
  `full_name` (120), `role: Role`, `camp_id` (FK `camps.id`, nullable, indexed),
  `is_active` (default true).
- `app/models/audit.py` `AuditLog` (`audit_log`): `actor_type: ActorType`,
  `actor_id: UUID | None`, `action` (64), `entity` (64), `entity_id: str | None` (64),
  `details` (JSONB, default `{}`), `created_at`. Index on (`entity`, `entity_id`).
- **Auto-discovery:** `app/models/__init__.py` imports every module in the package, so a new
  model file is picked up by `Base.metadata` and Alembic with no other change.

### Request dependencies (`app/api/deps.py`)

```python
SessionDep = Annotated[AsyncSession, Depends(get_session)]   # one session per request
async def get_current_user(session, credentials) -> CurrentUser  # 401 "not_authenticated"
CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]
def require_roles(*roles: Role) -> Callable[[CurrentUser], Awaitable[CurrentUser]]  # 403 "forbidden"
```

Usage: `user: Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]`.
`get_current_user` reloads the user on every request, so a deactivated user's token stops
working immediately. Services commit; one `session.commit()` per request.

### Schemas (`app/schemas/`)

```python
# common.py
Email = Annotated[str, ...]            # trimmed, lowercased, validated, max 254
class Envelope[T](BaseModel): data: T
class PageMeta(BaseModel): page: int; page_size: int; total: int
class Page[T](BaseModel): data: list[T]; meta: PageMeta
class PageParams:                      # dependency: ?page>=1, ?page_size 1..100 (default 20)
    page: int; page_size: int
    offset: int; limit: int            # properties
    def meta(self, total: int) -> PageMeta
# auth.py
class CurrentUser(BaseModel): id: UUID; email: str; full_name: str; role: Role; camp_id: UUID | None
class LoginRequest(BaseModel): email: Email; password: str
class LoginResult(BaseModel): access_token: str; token_type: "bearer"; expires_in: int; user: CurrentUser
# camps.py
class CampOut(BaseModel): id; name; district; address_text: str | None; created_at; updated_at
```

Usage: `params: Annotated[PageParams, Depends()]`, return
`Page[ItemOut](data=items, meta=params.meta(total))`.

### Audit (`app/services/audit.py`)

```python
async def record_audit(session: AsyncSession, *, actor_type: ActorType, actor_id: UUID | None,
                       action: str, entity: str, entity_id: UUID | str | None = None,
                       details: dict[str, Any] | None = None) -> AuditLog
```

Adds the row to the session; the caller commits it together with the change it describes.
Never put passwords, tokens, phone numbers or private-fact answers in `details`.

### Routers

- `app/api/v1/__init__.py` includes the `router` of every module in the package, sorted by
  module name. A new endpoint group is a new module with `router = APIRouter(prefix=...)`.
- `POST /api/v1/auth/login` `{email, password}` →
  `{data: {access_token, token_type: "bearer", expires_in, user}}`. Wrong email or password:
  401 `invalid_credentials` (identical responses). Inactive user with the right password:
  403 `account_disabled`. Audit actions: `login_succeeded`, `login_failed`
  (`details.reason`: `unknown_email`, `wrong_password`, `account_disabled`).
- `GET /api/v1/auth/me` → `{data: CurrentUser}`.
- `GET /api/v1/camps` (any signed-in user) → `{data: CampOut[]}` sorted by name.

### CLI

`python -m scripts.create_user --email E --name N --role admin|coordinator|volunteer
[--camp-id UUID] [--update]`. Password from `getpass` (typed twice) or, when stdin is not a
terminal, from the first line of stdin. Minimum 12 characters. `--update` changes an existing
account and re-activates it.

### Migrations

`0001` (pg_trgm) → `0002_kernel` (enums `user_role`, `person_sex`, `audit_actor_type`; tables
`camps`, `users`, `audit_log`). Downgrade drops them in reverse.

### Backend tests

- `tests/conftest.py`: guards against running on the dev database, migrates the test database
  to head once per run, generates fresh secrets per run, and provides:
  - `client` (httpx `AsyncClient` on the app; every response body is recorded for leak checks),
  - `db_session` (an `AsyncSession` on the test database),
  - `clean_db` (truncates every table except `alembic_version`),
  - `leak_recorder` (all response bodies, log lines and Alembic output of the run),
  - `make_client(app)`, `run_alembic(*args)`, `truncate_all_tables()`.
- Opt in to a clean database for each test in a feature folder with
  `tests/<feature>/conftest.py`:

  ```python
  @pytest.fixture(autouse=True)
  def _clean_database(clean_db: None) -> None: ...
  ```

- `tests/factories.py`:

  ```python
  DEFAULT_PASSWORD = "correct-horse-battery-staple"
  async def make_camp(name: str | None = None, *, district: str = "Dadu",
                      address_text: str | None = None) -> Camp
  async def make_user(role: Role | str, camp: Camp | None = None, *, email: str | None = None,
                      full_name: str | None = None, password: str = DEFAULT_PASSWORD,
                      is_active: bool = True) -> User
  def auth_headers(user: User) -> dict[str, str]
  ```

- Coverage is configured for SQLAlchemy's greenlets (`[tool.coverage.run]`), so
  `pytest --cov=app` reports lines after awaited queries correctly.

## 3. Frontend

### API client (`src/api/client.ts`)

```ts
apiRequest<T>(path: string, options?: RequestOptions): Promise<T>              // unwraps {data}
apiRequestPage<T>(path: string, options?: RequestOptions): Promise<PageResult<T>> // {data, meta}
toQueryString(params: Record<string, string | number | boolean | null | undefined>): string
interface RequestOptions { method?: 'GET'|'POST'|'PATCH'|'DELETE'; body?: unknown; signal?: AbortSignal; token?: string }
interface PageMeta { page: number; page_size: number; total: number }
interface PageResult<T> { data: T[]; meta: PageMeta }
class ApiError extends Error { code: string; status: number; details: unknown; requestId: string | null }
```

The stored token is sent automatically. A 401 from any path except `/auth/login` clears the
token and signs the user out (the login page then says the session expired). For 422
`validation_error`, `error.details` is `[{field, message}]`.

### Auth (`src/auth/`)

```ts
type Role = 'admin' | 'coordinator' | 'volunteer'
const ROLE_LABELS: Record<Role, string>
interface CurrentUser { id: string; email: string; full_name: string; role: Role; camp_id: string | null }
useAuth(): { user: CurrentUser | null; isLoading: boolean; loadError: ApiError | null;
             sessionExpired: boolean; login(email, password): Promise<CurrentUser>;
             logout(): void; retry(): void }
<RequireAuth>…</RequireAuth>            // redirects to /login?next=<path+search>
<RequireRole roles={['admin']}>…</RequireRole>  // "You don't have access to this page"
token-store.ts: getToken(), setToken(t), clearToken(), onSessionExpired(fn) => unsubscribe
```

### Feature registry (`src/features/registry.ts`)

```ts
type FeatureRoute = { path: string; element: ReactNode; roles?: Role[]; nav?: { label: string; order: number } }
navItemsFor(role: Role, routes?: readonly FeatureRoute[]): NavItem[]
```

Each `src/features/<name>/routes.tsx` exports `featureRoutes: FeatureRoute[]`; they are
collected with `import.meta.glob` and placed inside `RequireAuth` and `AppShell`. A route with
`roles` is wrapped in `RequireRole`; its `nav` link is shown only to those roles. `/login` is
public; `*` is the not-found page. The kernel registers `/` (temporary welcome page, nav "Home",
order 0) until Iteration 3 owns `/`; the merge removes the kernel's version.

### UI kit (`src/components/ui/`, import from `'../../components/ui'`)

All form controls take `label`, `hint`, `error` and every native attribute (including `ref`
for react-hook-form's `register`); hint and error are linked with `aria-describedby`, and an
error sets `aria-invalid`.

| Component | Props beyond the native element |
| --- | --- |
| `Button` | `variant: 'primary'|'secondary'|'danger'|'ghost'`, `loading`, `loadingText` (defaults to `type="button"`) |
| `TextField` | `label`, `hint`, `error`, `requiredMark`, `trailing` (node after the input, e.g. show/hide) |
| `TextArea` | `label`, `hint`, `error`, `requiredMark` |
| `SelectField` | `label`, `hint`, `error`, `requiredMark`, `options: {value, label}[]`, `placeholder` |
| `Checkbox` | `label`, `hint`, `error` |
| `Card` | `title`, `actions`, `children` (a labelled region when titled) |
| `PageHeader` | `title` (the page's h1), `description`, `actions`, `eyebrow` |
| `StatusChip` | `tone: 'neutral'|'info'|'ok'|'warn'|'danger'` |
| `EmptyState` | `title`, `description`, `action` |
| `ErrorState` | `title`, `message`, `onRetry`, `retrying` (role `alert`) |
| `Skeleton` | `lines`, `label` (role `status`) |
| `Dialog` | `open`, `title`, `description`, `children`, `footer`, `onClose` (native `<dialog>`, focus trapped, Escape calls `onClose`, focus returns to the opener) |
| `ConfirmDialog` | `open`, `title`, `description`, `children`, `confirmLabel`, `cancelLabel`, `tone`, `busy`, `error`, `onConfirm`, `onCancel` |
| `Pagination` | `page`, `pageSize`, `total`, `onPageChange`, `label` |
| `UrduText` | span with `lang="ur"`, `dir="rtl"`, `font-urdu`; `hasUrdu(text)` detects Urdu script |
| `cx(...classes)` | class-name join helper |

### Layout

`src/layout/AppShell.tsx`: header, role-filtered navigation (collapsible "Menu" button below
768 px), the user's name and role, **Sign out**, a skip link, and `<main id="main">`. Pages
render inside it and start with `PageHeader` (their `h1`).

### Frontend tests (`src/test/render.tsx`)

```ts
testUsers: Record<Role, CurrentUser>   // volunteer.camp_id === TEST_CAMP_ID
renderWithProviders(ui, { route?, path?, user?: CurrentUser | null, extraRoutes? })
  -> render result + { router, queryClient, events }   // events = userEvent.setup()
renderApp({ route?, user?, features? })                // whole app incl. shell and guards
mockFetch({ 'GET /found-persons/:id': (req) => ok(body) })  -> { fetchMock, requests }
ok(data, status?) / page(items, meta?) / fail(status, code, message, details?)
createTestQueryClient()                                // retries off
```

`req` has `method`, `path`, `query`, `params`, `body`, `headers`. An unmocked call answers 500
`unmocked_request`. `src/test/setup.ts` clears the token and stubs after each test.

### End to end

`e2e/global-setup.ts` creates or resets `e2e-admin@milaap.test` through the CLI with a random
password each run; specs read `E2E_ADMIN_EMAIL` and `E2E_ADMIN_PASSWORD` (helpers
`adminCredentials()` and `signIn(page, email, password)` in `e2e/session.ts`). Playwright starts
Uvicorn and Vite itself; the backend uses `backend/.env` (`DATABASE_URL`).
