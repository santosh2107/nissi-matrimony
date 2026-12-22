# CLAUDE.md

Guidance for Claude Code (or any agent) working in this repository.

## What this project is

Nissi Matrimony: a modular-monolith matrimonial platform. Backend (FastAPI),
mobile (React Native TS, Android-first), admin panel (React + TS), Postgres,
Redis, Docker Compose. See `docs/architecture.md` for the full picture and
`docs/sprints/` for what's been built so far.

## Sprint boundary — read this before adding anything

Work follows the SRS sprint plan, one sprint at a time. `docs/sprint-tracker.md`
shows the current sprint and the client decisions each one needs. Payments arrived
in Sprint 9; until a real provider is configured, purchases use the `mock`
provider, which staging and production refuse. Notifications arrived in
Sprint 10; pushes use the `console` mock until a Firebase project exists. The admin panel
arrived in Sprint 11. Do not add
business-domain code "while you're in there", and do not begin a sprint until
the owner has approved the previous one.

## Product rules (from the SRS)

- Enforce RBAC, ownership, privacy, blocks and subscription entitlements on the
  server. Client-side checks (including admin-web's `ProtectedRoute`) are only UX.
- Never trust client-supplied IDs, roles, prices or payment success. Use
  transactions, database constraints and idempotency for critical actions.
- Never hardcode secrets, prices or limits.
- Development mocks must be explicit and impossible to enable in production.
- Never log secrets or sensitive member data.
- Every schema change is an Alembic migration.
- Screens handle loading, empty, success and error states.
- Report actual command results. Never claim a check passed that was not run.

## Backend conventions (`backend/`)

- Everything lives under `app/`. Domain modules (once they exist) get their
  own package, e.g. `app/modules/auth/`, each with its own `models.py`,
  `schemas.py`, `repository.py`, `service.py`, `router.py` — don't scatter domain
  logic across `core/`.
- Routers call services, services call repositories. Repositories subclass
  `BaseRepository` (`app/db/repository.py`) and only flush; the service commits.
- Every endpoint returns the standard envelope from `app/core/responses.py`
  (`success_response` / `error_response`). Never return a bare dict or model
  directly. The only exception is a file download, such as the photo endpoint.
- Decide who may see a profile or photo only through
  `app/modules/profiles/visibility.py`.
- Decide who may chat or see contact details only through
  `app/modules/connections/eligibility.py`, checked on every action.
- Record every staff decision with `app/modules/moderation/audit.py`
  (`audit.record`) in the same transaction; `details` holds ids and reasons,
  never documents, messages or contact details. Audit rows cannot be changed.
- Decide what a member's membership allows only through
  `app/modules/billing/entitlements.py`; chat and contact add it in
  `eligibility.py` after privacy and consent. Never unlock anything from the
  app's report of a payment: only `billing/service.py` activates a plan, after
  the provider confirms the payment. Payments and invoices cannot be changed.
- Tell members about something by publishing an `app/core/events.py` event
  after the commit (ids only) and handling it in
  `app/modules/notifications/handlers.py`, with a dedupe key. Notices never
  carry names, message text, contact details or documents.
- Admin endpoints check a permission from `app/modules/admin/permissions.py`
  (`require_permission`), not a list of roles. A setting staff may change is
  declared in `app/modules/platform/registry.py` with its type and limits;
  never put a secret there.
- Identity documents are read only through `app/modules/verification/`:
  encrypted at rest, served to verification staff by short-lived signed links,
  never in a member API.
- Raise `app/core/exceptions.py` subclasses for expected failure cases
  (`NotFoundException`, `ValidationException`, etc.) — they're converted to
  the envelope automatically by the handlers registered in `main.py`. Don't
  catch-and-reformat errors inside endpoint functions.
- Protect endpoints with `CurrentUser` or `require_roles(...)` from
  `app/modules/auth/dependencies.py`. Import each module's models in
  `alembic/env.py`.
- All config comes from `app/core/config.py` (`get_settings()`), sourced from
  env vars / `.env`. Never hardcode a URL, secret, or business rule constant.
- New domain models register on `app/db/base.py`'s `Base`; then
  `alembic revision --autogenerate -m "..."` from inside the `backend/`
  container (`docker compose run --rm backend alembic revision --autogenerate -m "..."`).
- Routes are versioned: new endpoints go in `app/api/v1/endpoints/`, wired
  into `app/api/v1/router.py`. A breaking change gets a `v2` package, not a
  mutation of `v1`.
- Lint: `ruff check .` (config in `pyproject.toml`). Tests: `pytest`, run
  against a real Postgres/Redis, not mocks. `tests/conftest.py` recreates a
  separate `<database>_test` from the migrations on every run; use its `client`
  and `db_session` fixtures.

## Mobile conventions (`mobile/`)

- Theme tokens (`src/theme/`) are the only source of colors/spacing/type —
  never inline a hex value or raw number in a screen or component.
- Reusable primitives live in `src/components/`; screens compose them, they
  don't define their own buttons/cards/text styles.
- Use `AppTextInput` for form fields and `LoadingState` / `ErrorState` /
  `EmptyState` for screen states.
- API calls go through `src/services/api/` (`apiClient` + a `*Service.ts` per
  domain) — screens never call `axios` directly.
- `API_BASE_URL` comes from `.env` via `react-native-dotenv` (`@env` module),
  never hardcoded.
- Session state comes from `useAuth()` (`src/store/`); forms submit through
  `useSubmit()`. Tokens are never stored outside `refreshTokenStore`.
- New screens register in `src/navigation/`.

## Admin-web conventions (`admin-web/`)

- Same theme-token discipline as mobile; tokens in `src/theme/` map to the
  CSS custom properties in `src/index.css`.
- Pages live under `src/layouts/DashboardLayout`'s `<Outlet />`; sidebar nav
  items live in `src/layouts/Sidebar.tsx`.
- Every portal page goes inside `ProtectedRoute` in `src/App.tsx`. Never put a
  token in browser storage.
- API calls go through `src/services/api/`, mirroring the mobile pattern.

## Running things locally

See the root `README.md` — it has the exact commands for Docker Compose,
admin-web, and mobile. Backend tests/lint run **inside Docker** by default; the
README also covers running without Docker. Mobile and admin-web need Node 22.12+.

## Before marking a sprint done

Run, in order: backend `ruff check .` + `pytest` (via docker compose run),
admin-web `npm run lint` + `npm run test` + `npm run build`, mobile
`npx tsc --noEmit` + `npm run lint` + `npm test`. Fix failures before calling
anything "done."
