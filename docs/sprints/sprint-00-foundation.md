# Sprint 0 — Project Foundation

**Status:** Complete
**Scope:** Repository, backend, mobile, admin-web scaffolding, design
foundation, Docker/env wiring, docs, CI. No business-domain features.

## Checklist

| # | Item | Status | Notes |
|---|------|--------|-------|
| 1 | Modular monolith repo layout (`backend/`, `mobile/`, `admin-web/`, `docs/`) | Done | |
| 2 | FastAPI + Postgres + SQLAlchemy + Alembic + Redis wiring | Done | No migrations yet — no domain models exist |
| 3 | Centralized exceptions, standard response envelope, request validation, logging, API versioning | Done | `app/core/*`, `/api/v1` prefix |
| 4 | React Native mobile app: components, navigation, theme, API service layer | Done | `mobile/src/*` |
| 5 | Design foundation: colors, typography, spacing, responsive layouts | Done | Mirrored between mobile (`src/theme`) and admin-web (`src/theme` + CSS vars) |
| 6 | Bottom nav: Home, Discover, Interests, Chat, Profile | Done | Placeholder screens only |
| 7 | React admin panel: responsive dashboard + sidebar | Done | `admin-web/src/layouts/*`, `pages/Dashboard.tsx` |
| 8 | Env vars, Docker Compose, DB/Redis health-check API | Done | `docker-compose.yml`, `GET /api/v1/health` |
| 9 | README, CLAUDE.md, architecture docs, sprint tracking | Done | this file + `docs/architecture.md` |
| 10 | Testing, linting, build validation | Done | backend: ruff + pytest (Docker); mobile: tsc + eslint + jest; admin-web: tsc + oxlint + vitest + vite build; CI in `.github/workflows/ci.yml` |

## Verified locally

- Backend: `ruff check .` clean, `pytest` 2/2 passing against real
  Postgres+Redis (via docker-compose), `GET /api/v1/health` returns
  `{"success": true, "data": {"database": "up", "cache": "up"}, ...}`.
- Mobile: `tsc --noEmit` clean, `eslint .` clean, `jest` 3/3 suites passing,
  Android debug APK (`./gradlew assembleDebug`) **builds successfully**.
- Admin-web: `tsc -b` clean, `oxlint` clean, `vitest run` 1/1 passing,
  `vite build` succeeds, dev server serves the dashboard shell.

## Known limitations / deferred

- No domain models, no Alembic migrations yet — intentional, nothing to
  migrate until the next sprint introduces a model.
- Mobile app not visually verified on an emulator/physical device in this
  session — only `assembleDebug` (compiles + packages) was run, not
  `run-android` against a running emulator.
- No authentication exists yet, so the admin panel and mobile app have no
  login — every screen/page is reachable without credentials. This is
  expected for this sprint and must not be treated as a security gap to fix
  here.

## Explicitly out of scope for this sprint (future sprints)

Authentication, matrimonial profiles & partner preferences, profile
discovery & smart matchmaking, interests, real-time chat, profile
verification, subscriptions & payments, and push/in-app notifications.
