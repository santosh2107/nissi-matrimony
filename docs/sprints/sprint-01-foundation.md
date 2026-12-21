# Sprint 1 — Project Foundation

**Status:** Built, awaiting owner approval
**Scope:** SRS Sprint 1. The first pass is recorded in
[sprint-00-foundation.md](sprint-00-foundation.md); this page covers the
requirements that pass left open.

## Added

| SRS requirement | What was added |
|-----------------|----------------|
| Readiness check for database and Redis | `GET /api/v1/health/ready`: 503 when either is down. `/health` is unchanged |
| Initial migration | `0001_baseline`: empty by design, since the sprint allows no business tables. Constraint naming convention set on `Base` |
| Repositories layer | `BaseRepository`; routers → services → repositories documented |
| Environment validation | `APP_ENV` accepts only known values. Staging and production refuse to start with debug on or open CORS |
| Test fixtures | `tests/conftest.py`: tests build a separate `<database>_test` from the migrations and never touch development data |
| Reusable inputs and loading/error/empty states | Mobile `AppTextInput`, `LoadingState`, `ErrorState`, `EmptyState`; the Profile screen now uses them and can retry |
| Protected-route scaffolding | Admin `ProtectedRoute` and login placeholder. A build has no way in until Sprint 2; local development uses `VITE_DEV_AUTH_BYPASS` |
| CI | Node 20 → 22: the React Native app and Vitest both require it |
| Documentation | API reference, sprint tracker, SRS product rules in `CLAUDE.md` |

Also fixed: status bar icons were white on the light background when the phone
was in dark mode.

## Verification (22 December 2026)

Run on Windows without Docker, against Postgres 16.15 and Redis 7.4.11.

| Check | Result |
|-------|--------|
| Backend `ruff check .` | Clean |
| Backend `pytest` | 14 passed, including a fresh-database migration, downgrade and re-upgrade |
| Mobile `tsc --noEmit`, `eslint` | Clean |
| Mobile `jest` | 8 passed |
| Admin `oxlint`, `vite build` | Clean |
| Admin `vitest` | 4 passed |

## Not verified

- **Docker Compose:** Docker is not installed on the development machine, so the
  compose stack and the Node 22 admin image were not run.
- **CI:** the updated workflow runs only once the branch is pushed.
- **Fresh Android build:** the JavaScript was tested in the previously built
  debug APK. This sprint changes no native code.

## Known limitations

- No authentication: the admin panel and app have no login until Sprint 2.
- The API has no rate limiting yet; the SRS schedules it with authentication.
