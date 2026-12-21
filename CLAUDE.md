# CLAUDE.md

Guidance for Claude Code (or any agent) working in this repository.

## What this project is

Nissi Matrimonial: a modular-monolith matrimonial platform. Backend (FastAPI),
mobile (React Native TS, Android-first), admin panel (React + TS), Postgres,
Redis, Docker Compose. See `docs/architecture.md` for the full picture and
`docs/sprints/` for what's been built so far.

## Sprint boundary — read this before adding anything

Sprint 0 (foundation) is scaffolding only: config, the response envelope,
exception handling, the design system, navigation shells, and tooling. There
is **no auth, no profile model, no matching, no chat** yet. Do not add
business-domain code "while you're in there" — check
`docs/sprints/sprint-00-foundation.md` for what's in scope for the current
sprint before adding a new module, table, or screen with real logic.

## Backend conventions (`backend/`)

- Everything lives under `app/`. Domain modules (once they exist) get their
  own package, e.g. `app/modules/auth/`, each with its own `models.py`,
  `schemas.py`, `service.py`, `router.py` — don't scatter domain logic across
  `core/`.
- Every endpoint returns the standard envelope from `app/core/responses.py`
  (`success_response` / `error_response`). Never return a bare dict or model
  directly.
- Raise `app/core/exceptions.py` subclasses for expected failure cases
  (`NotFoundException`, `ValidationException`, etc.) — they're converted to
  the envelope automatically by the handlers registered in `main.py`. Don't
  catch-and-reformat errors inside endpoint functions.
- All config comes from `app/core/config.py` (`get_settings()`), sourced from
  env vars / `.env`. Never hardcode a URL, secret, or business rule constant.
- New domain models register on `app/db/base.py`'s `Base`; then
  `alembic revision --autogenerate -m "..."` from inside the `backend/`
  container (`docker compose run --rm backend alembic revision --autogenerate -m "..."`).
- Routes are versioned: new endpoints go in `app/api/v1/endpoints/`, wired
  into `app/api/v1/router.py`. A breaking change gets a `v2` package, not a
  mutation of `v1`.
- Lint: `ruff check .` (config in `pyproject.toml`). Tests: `pytest`, run
  against the real Postgres/Redis from docker-compose, not mocks.

## Mobile conventions (`mobile/`)

- Theme tokens (`src/theme/`) are the only source of colors/spacing/type —
  never inline a hex value or raw number in a screen or component.
- Reusable primitives live in `src/components/`; screens compose them, they
  don't define their own buttons/cards/text styles.
- API calls go through `src/services/api/` (`apiClient` + a `*Service.ts` per
  domain) — screens never call `axios` directly.
- `API_BASE_URL` comes from `.env` via `react-native-dotenv` (`@env` module),
  never hardcoded.
- New screens register in `src/navigation/`.

## Admin-web conventions (`admin-web/`)

- Same theme-token discipline as mobile; tokens in `src/theme/` map to the
  CSS custom properties in `src/index.css`.
- Pages live under `src/layouts/DashboardLayout`'s `<Outlet />`; sidebar nav
  items live in `src/layouts/Sidebar.tsx`.
- API calls go through `src/services/api/`, mirroring the mobile pattern.

## Running things locally

See the root `README.md` — it has the exact commands for Docker Compose,
admin-web, and mobile. Backend tests/lint run **inside Docker**, not on the
host (no local Python assumed).

## Before marking a sprint done

Run, in order: backend `ruff check .` + `pytest` (via docker compose run),
admin-web `npm run lint` + `npm run test` + `npm run build`, mobile
`npx tsc --noEmit` + `npm run lint` + `npm test`. Fix failures before calling
anything "done."
