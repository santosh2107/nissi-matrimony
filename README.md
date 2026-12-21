# Nissi Matrimonial

A matrimonial matchmaking platform (Shaadi.com-style) built as a modular
monolith: FastAPI backend, React Native (TypeScript, Android-first) mobile
app, React + TypeScript admin panel, PostgreSQL, Redis, Docker Compose.

This is **Sprint 0 — Project Foundation**: scaffolding, configuration, the
design system, navigation shells, and tooling only. No matchmaking, auth, or
chat business logic exists yet — see
[`docs/sprints/sprint-00-foundation.md`](docs/sprints/sprint-00-foundation.md).

## Repository layout

```
nissi-matrimony/
├── backend/      FastAPI modular monolith (Postgres + SQLAlchemy + Alembic + Redis)
├── mobile/       React Native TypeScript app, Android-first
├── admin-web/    React + TypeScript admin panel (Vite)
├── docs/         Architecture and sprint tracking docs
└── docker-compose.yml
```

Each app runs independently — none depends on the others being up to start,
except that the mobile app and admin panel call the backend's API at runtime.

## Prerequisites

- Docker + Docker Compose (for the backend, Postgres, Redis)
- Node.js 20+ and npm (for mobile and admin-web)
- For Android builds: JDK 17, Android SDK (`ANDROID_HOME` set)

## Running everything locally

### 1. Backend + Postgres + Redis (Docker Compose)

```bash
cp .env.example .env          # adjust ports if 5432/6379/8000/5173 are taken locally
docker compose up -d postgres redis
docker compose run --rm backend pytest     # run tests
docker compose run --rm backend ruff check .   # lint
docker compose up -d backend
curl http://localhost:8000/api/v1/health   # should return {"success": true, ...}
```

API docs (Swagger UI) are served at `http://localhost:8000/docs`.

### 2. Admin panel (Vite dev server)

```bash
cd admin-web
cp .env.example .env
npm install
npm run lint
npm run test
npm run build
npm run dev          # http://localhost:5173
```

Or via Docker Compose (same port, container instead of local Node):

```bash
docker compose --profile dev up -d admin-web
```

### 3. Mobile app (React Native, Android)

```bash
cd mobile
cp .env.example .env
npm install
npx tsc --noEmit
npm run lint
npm test
npm run android      # requires an emulator or device; or:
cd android && ./gradlew assembleDebug
```

The app targets `http://10.0.2.2:8000/api/v1` by default, which reaches the
host machine's backend from the Android emulator.

## Standard API response envelope

Every backend endpoint returns:

```json
{ "success": true, "data": { ... }, "error": null, "meta": null }
```

or, on failure:

```json
{ "success": false, "data": null, "error": { "code": "...", "message": "...", "details": null }, "meta": null }
```

See [`docs/architecture.md`](docs/architecture.md) for the full contract and
module layout.
