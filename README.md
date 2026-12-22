# Nissi Matrimony

A matrimonial matchmaking platform (Shaadi.com-style) built as a modular
monolith: FastAPI backend, React Native (TypeScript, Android-first) mobile
app, React + TypeScript admin panel, PostgreSQL, Redis, Docker Compose.

The project is at **Sprint 11 — Admin panel and reports**: members
can register, build a profile with photos and submit it, staff approve
profiles in the admin panel, members search approved profiles and get
explained, scored matches, send and answer interests, connect, shortlist,
block and report, chat with their connections in real time, and optionally
verify their identity. Staff review identity documents, handle reports,
suspend and reinstate members, and super admins read the audit log. Members
can buy membership plans (paid features: advanced search filters, more
interests, a visibility boost, and optionally chat and contact access); finance
staff configure plans, prices and coupons, see payments and issue refunds.
Members have a dashboard of their activity and in-app notifications (with
push and email choices) for interests, messages, views, matches, verification
and payments.
Staff work in an admin panel with a dashboard, member search, staff
accounts, settings, home-screen banners, information pages, master lists,
push campaigns and CSV exports, each limited to what their role allows.
Until a Razorpay account is configured, purchases use a development mock that
takes no money — see the [sprint tracker](docs/sprint-tracker.md).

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
- Node.js 22.12+ and npm (for mobile and admin-web)
- For Android builds: JDK 17, Android SDK (`ANDROID_HOME` set)

## Running everything locally

### 1. Backend + Postgres + Redis (Docker Compose)

```bash
cp .env.example .env          # adjust ports if 5432/6379/8000/5173 are taken locally
docker compose up -d postgres redis
docker compose run --rm backend pytest     # run tests
docker compose run --rm backend ruff check .   # lint
docker compose run --rm backend alembic upgrade head   # apply migrations
docker compose up -d backend
curl http://localhost:8000/api/v1/health   # should return {"success": true, ...}
curl http://localhost:8000/api/v1/health/ready   # 503 if Postgres or Redis is down
```

API docs (Swagger UI) are served at `http://localhost:8000/docs`.

#### Without Docker

Needs Python 3.12, and Postgres 16 and Redis 7 running locally. Set their URLs in
`backend/.env` first.

```bash
cd backend
cp .env.example .env
python -m venv .venv                 # then activate it
pip install -r requirements-dev.txt
alembic upgrade head
ruff check .
pytest                               # recreates <database>_test; never touches the dev database
uvicorn app.main:app --reload --reload-dir app
```

#### Development codes and staff accounts

With `SMS_PROVIDER=console` and `EMAIL_PROVIDER=console`, one-time codes are not
sent; look for `[DEV MESSAGE]` in the backend log. Staging and production refuse
to start with these providers.

Create a staff account for the admin panel (it asks for a password):

```bash
docker compose run --rm backend python -m app.modules.auth.create_staff you@example.com super_admin
# without Docker, from backend/: python -m app.modules.auth.create_staff ...
```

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

On a physical phone over USB, set `API_BASE_URL=http://localhost:8000/api/v1` in
`mobile/.env` and forward the ports each time the phone is connected:

```bash
adb reverse tcp:8081 tcp:8081
adb reverse tcp:8000 tcp:8000
```

Restart Metro with `npm start -- --reset-cache` after changing `.env`.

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
