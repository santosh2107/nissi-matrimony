# Architecture

## Overview

Nissi Matrimony is a **modular monolith**: one backend process, organized
into domain modules, rather than microservices. This keeps Sprint-0-scale
development simple while leaving a clean seam to extract a service later if a
domain (e.g. chat) ever needs to scale independently.

```
┌─────────────┐     ┌─────────────┐
│ Mobile (RN) │     │ Admin (Vite)│
└──────┬──────┘     └──────┬──────┘
       │   HTTPS /api/v1   │
       └─────────┬─────────┘
                  ▼
         ┌──────────────────┐
         │   FastAPI backend │
         │  (modular monolith)│
         └────────┬──────────┘
                   │
        ┌──────────┴──────────┐
        ▼                     ▼
  ┌───────────┐        ┌───────────┐
  │ PostgreSQL│        │   Redis   │
  └───────────┘        └───────────┘
```

## Backend module layout (`backend/app/`)

```
app/
├── main.py            # app factory: CORS, middleware, exception handlers, router mount
├── core/
│   ├── config.py      # Settings (env-driven), get_settings()
│   ├── logging.py      # structured logging setup
│   ├── exceptions.py   # AppException hierarchy
│   ├── events.py       # in-process domain events, published after commit (ids only)
│   ├── health.py       # Postgres/Redis probes behind both health endpoints
│   └── responses.py    # standard envelope (success_response/error_response/ApiResponse)
├── api/
│   └── v1/
│       ├── router.py           # aggregates all v1 sub-routers
│       └── endpoints/
│           └── health.py       # GET /api/v1/health, /api/v1/health/ready
├── db/
│   ├── base.py        # SQLAlchemy declarative Base + constraint naming convention
│   ├── repository.py  # BaseRepository: get/add/delete, flushes but never commits
│   └── session.py     # engine, SessionLocal, get_db()
├── cache/
│   └── redis.py       # Redis connection pool, get_redis()
├── modules/
│   ├── auth/          # OTP, passwords, Google, sessions, role guards, SMS/email adapters
│   ├── users/         # accounts, roles, deletion requests (erased by moderation/retention.py)
│   ├── profiles/      # profile sections, photos, privacy, approval; visibility.py decides who sees what
│   ├── discovery/     # search, new and nearby lists, profile views, saved and recent searches
│   ├── matchmaking/   # scoring.py (pure, replaceable ranker), recommendations, daily matches, feedback
│   ├── connections/   # interests, connections, shortlist, blocks, reports; eligibility.py for chat and contact
│   ├── chat/          # conversations, messages, receipts, attachments; realtime.py (Redis Pub/Sub, presence)
│   ├── verification/  # identity documents: encrypted storage, staff review, signed links, retention
│   ├── moderation/    # report categories and queue, warnings, suspension, audit.py, retention.py (daily job)
│   ├── billing/       # plans, orders, payments, invoices, refunds, coupons; entitlements.py decides
│   │                  # what a membership allows; providers.py (Razorpay, development mock)
│   ├── notifications/ # notices, preferences, devices, templates, delivery logs; handlers.py turns
│   │                  # events into notices; jobs.py (delivery worker, expiry reminders); FCM push
│   ├── dashboard/     # the member's counts, read from the other modules' services
│   ├── admin/         # permissions.py (what each staff role may do), staff dashboard,
│   │                  # member lookup, staff accounts, CSV exports
│   ├── platform/      # settings: registry.py (keys, types, limits, env defaults) + overrides
│   └── content/       # banners, versioned information pages, master lists
```

Each future domain module follows the same internal shape: `models.py`,
`schemas.py`, `repository.py`, `service.py`, `router.py`. Routers call services,
services call repositories, and the service owns the transaction. The router
registers itself on `app/api/v1/router.py`.

## API versioning

All routes are mounted under `API_V1_PREFIX` (default `/api/v1`). A breaking
change to a domain's contract gets a new `app/api/v2/` package and its own
router — `v1` is never mutated in place once clients depend on it.

## Standard response envelope

Every endpoint — success or failure — returns the same shape:

```json
{ "success": true,  "data": { ... }, "error": null,  "meta": null }
{ "success": false, "data": null,    "error": { "code": "NOT_FOUND", "message": "...", "details": null }, "meta": null }
```

Handlers never build this by hand: success paths return
`success_response(data=...)`, failure paths raise an `AppException` subclass
(or let FastAPI's validation/HTTP errors happen) — `main.py`'s registered
exception handlers do the conversion centrally.

## Mobile layer layout (`mobile/src/`)

```
src/
├── theme/        colors.ts, typography.ts, spacing.ts — single source of truth
├── assets/       logo.png: the client's logo, white background made transparent
├── components/   AppText, AppButton, AppTextInput, Card, ScreenContainer, Avatar,
│                 LoadingState, ErrorState, EmptyState, FormScreen, ChoiceChips, Checkbox,
│                 BrandLogo, InfoSection, ProfileCardItem
├── store/        AuthContext (session), ProfileContext (the member's own profile),
│                 DiscoverContext (the current search, shared by the Discover screens),
│                 ChatContext (the chat socket and the unread count)
├── hooks/        useSubmit: one request at a time, with form errors
├── navigation/    RootNavigator → BottomTabNavigator; the Profile tab is ProfileNavigator,
│                  the Discover tab is DiscoverNavigator, the Home tab is HomeNavigator,
│                  the Interests tab is InterestsNavigator, the Chat tab is ChatNavigator
├── screens/      tab screens; auth/ for sign-in; profile/ for profile setup and editing;
│                 discover/ for results, filters, saved searches and profile detail;
│                 matches/ for the Home tab's matches, must-haves and the score section;
│                 interests/ for the Interests tab; connections/ for profile actions
│                 and blocked members; chat/ for conversations; profile/VerificationScreen
└── services/api/ apiClient (axios), config.ts (.env-driven base URL), *Service.ts per domain
```

The bottom tab bar (`Home`, `Discover`, `Interests`, `Chat`, `Profile`) is the
app's top-level navigation. Each tab has its own stack navigator.

## Admin layout (`admin-web/src/`)

```
src/
├── theme/        mirrors mobile's tokens, backed by CSS custom properties in index.css
├── auth/         StaffAuthProvider, useStaffAuth, ProtectedRoute, RequireRole, roles.ts
├── layouts/      DashboardLayout (+ Sidebar, Topbar) — the shell every page renders inside
├── pages/        Dashboard, Login, profiles/ (approval queue and review), verification/
│                 (identity queue and review), reports/ (report queue and decisions),
│                 audit/ (audit log), billing/ (plans, payments and refunds, coupons),
│                 members/, staff/, settings/, content/ (banners, pages, master data),
│                 campaigns/ (campaigns, templates), exports/, shared/ (confirm dialog)
└── services/api/ same apiClient/error-normalization pattern as mobile
```

The sidebar and routes follow the staff member's roles (`auth/roles.ts`):
verification staff see Profiles and Verification, support staff see Reports,
finance staff see Plans, Payments and Coupons, super admins see everything
including the Audit log, Staff, Settings and Master data. Members, the
dashboard and exports are shared, each showing what the role allows. This
only shapes the page; the API checks every request.

## Admin permissions and settings

Staff roles map to permissions in code (`admin/permissions.py`); endpoints
added from Sprint 11 depend on `require_permission(...)` rather than naming
roles, so changing what a role may do is one edit. The staff dashboard
leaves out the sections a role may not see.

Settings an admin may change are declared in `platform/registry.py` with a
type, limits and a default taken from the environment. A change is stored
in `platform_settings` and audited; `platform.with_overrides(db)` gives the
matching service the effective values, and the match caches are cleared
when a matching setting changes. Secrets and provider settings are never in
the registry: they stay in the environment.

Campaigns are stored in `notification_campaigns` and sent by the same
notifications worker, which claims a due campaign (`SKIP LOCKED`), sends a
batch through the normal notice path (dedupe key `campaign:<id>`, member
choices respected) and moves its cursor on. CSV exports are built in
memory up to `EXPORT_MAX_ROWS` and recorded only in the audit log.

## Payments

A purchase is priced on the server: the app sends only the plan price's id and
an optional coupon. The server opens an order with the provider; the app pays
on the provider's page and sends back the result; the server checks the
signature with its secret, asks the provider for the payment's status and
amount, and only then records the payment, starts the membership and issues
the invoice, in one transaction that locks the order. The provider's signed
webhook does the same; whichever arrives second finds the order paid and
changes nothing. Webhook events are stored once by their event id.

Entitlements (`billing/entitlements.py`) are the free tier from configuration
plus every valid paid membership; they are separate from roles. Nothing has to
run for a membership to expire: validity is checked when it is used. Payments
and invoices are protected by a database trigger; erasing an account only
clears their link to it.

## Notifications

Modules publish domain events (`core/events.py`) after they commit; they carry
ids only. `notifications/handlers.py` turns them into notices in its own short
session, so a failure never touches the request. Each notice has a dedupe key
unique per member (`interest:<id>`, `payment:<id>`, `views:<day>`), so a
repeat adds nothing. The wording comes from `notification_templates`, filled
only with ids and counts.

Pushes and emails are queued as `notification_delivery_logs` in the same
transaction and sent by a worker (`python -m app.modules.notifications.jobs
deliver loop`). It locks each log (`SKIP LOCKED`, so several workers can run),
checks the member's status, choices, blocks and whether the notice was already
read, then sends. Failures are retried on `NOTIFY_RETRY_MINUTES`, then marked
failed; FCM tokens that no longer work are deleted. A daily `jobs remind`
tells members whose paid membership ends within `NOTIFY_EXPIRY_REMINDER_DAYS`;
the daily matches job tells members their matches are ready.
`PUSH_PROVIDER=console` is a development mock that staging and production
refuse.

## Brand

The product is **Nissi Matrimony**. Colours come from the client's logo
(plum `#7F0260`, gold `#D9A21B`) and live only in the theme tokens. The app
shows the logo through `BrandLogo`; the admin panel imports
`src/assets/logo.png`. The React Native component is still registered as
"Nissi Matrimonial" (`mobile/app.json` `name`, `MainActivity`), and the
Android package stays `com.nissimatrimonial.app`: these are internal, and
changing the package would make it a different app in the Play Store. Only
the display name changed.
