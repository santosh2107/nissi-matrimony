# Sprint 10 — Dashboard and notifications

**Status:** Approved (22 December 2026). The defaults below stay as built until
they are discussed with the client.
**Scope:** SRS Sprint 10. Endpoints are in
[api.md](../api.md#dashboard-and-notifications). No Firebase project exists yet,
so pushes go to a development mock (`PUSH_PROVIDER=console`) that logs that a
push went out and that staging and production refuse. The FCM adapter is built
and tested against recorded responses, not against a live project.

## Added

| Area | What was added |
|------|----------------|
| Dashboard | `GET /dashboard`: profile completion and status, recommended and new matches, pending interests received and sent, connections, shortlist, profile views (different members over `DASHBOARD_VIEWS_DAYS`, 30), unread messages, unread notices, membership and verification. Each count comes from the same service call as its list, so a blocked, hidden or removed member is never counted |
| Notices | In-app notices with a title, body and a deep link into the app, kept until the member's account is erased. Read one, read all, unread count, history in pages |
| Events | Interest received, interest accepted, new message (only when the member is not connected to chat), profile viewed, daily matches ready, identity verification approved or not, payment received, membership ending |
| Privacy | Notices never name the member who caused them and never carry message text, contact details or documents; the wording comes from `notification_templates`, filled only with ids and counts. Profile views are anonymous. Pushes carry the notice's id, kind and deep link only |
| Blocks | No notice is made when either member has blocked the other; notices made earlier disappear once either one blocks, and are not pushed |
| No duplicates | Each notice has a key unique per member (`interest:<id>`, `payment:<id>`, `views:<day>`, `expiry:<subscription>`), so a repeated request, event or webhook adds nothing. Messages in one conversation make one notice until it is read. Profile views make at most one notice a day |
| Preferences | Per kind and channel (in app, push, email). Defaults: in app and push on; email on for verification, payment and membership ending (`NOTIFY_EMAIL_DEFAULT_KINDS`) |
| Devices | A member registers a device token (Android or iOS) for pushes; it is never returned. A token signed in on another account moves to that account, so a shared phone never gets the previous member's pushes. Up to `DEVICES_PER_MEMBER_MAX` (10) per member; the oldest is dropped |
| Delivery | Pushes and emails are queued with the notice in one transaction and sent by a worker (`python -m app.modules.notifications.jobs deliver loop`). Before sending it checks again that the member is active, still wants that channel, has not blocked the sender and has not already read the notice. Failures retry after 1, 5 and 30 minutes (`NOTIFY_RETRY_MINUTES`), then are marked failed; each attempt is logged with a short reason, never the content. Dead FCM tokens are deleted. Several workers can run at once |
| Reminders | `python -m app.modules.notifications.jobs remind` (daily) tells members whose paid membership ends within `NOTIFY_EXPIRY_REMINDER_DAYS` (3) and is not continued by another, once per membership. The daily matches job tells each member their matches are ready, once a day |
| Push providers | `PUSH_PROVIDER`: `console` (development only; refused in staging and production), `fcm` (needs `FCM_PROJECT_ID` and `FCM_SERVICE_ACCOUNT_FILE`; the app refuses to start without them), or `disabled` |
| Mobile | Home › Dashboard (counts open their lists) and Home › Notifications (unread marked, tap marks read and opens the linked screen, mark all as read, pull to refresh, more on scroll). Profile › Notification settings (per kind and channel, saved at once). Loading, empty and error states on each |
| Database | Migration `0011`: `notifications`, `notification_preferences`, `device_tokens`, `notification_templates` (with the starting wording), `notification_delivery_logs` |

## Defaults to confirm

Each number or list is a setting.

- In-app and push notices are on for every kind; email is on only for
  verification, payment and membership ending.
- Profile views are told anonymously, at most once a day. Members cannot see
  who viewed them.
- Messages in one chat make one notice until the member reads it.
- Members are reminded 3 days before a paid membership ends.
- The dashboard counts profile views over the last 30 days.

## Still needed

- A Firebase project: the server's service-account file and project id, and
  the app's Firebase setup (`google-services.json` and the messaging library),
  so the app can get a device token and show pushes. The app's call to
  register the device (`notificationService.registerDevice`) is ready.
- Templates are edited in the database for now; editing them in the admin
  panel belongs to Sprint 11.
- The delivery worker and the daily `remind` job need to be scheduled where
  the app is deployed (Sprint 12).

## Verification (22 December 2026)

Run on Windows without Docker, against Postgres 16.15 and Redis 7.4.11.

| Check | Result |
|-------|--------|
| Backend `ruff check .` | All checks passed |
| Backend `pytest` | 256 passed (20 new in `test_notifications.py`, 3 new cases in `test_config.py`) |
| Migration `0011` | upgrade, downgrade, upgrade, `alembic check`: no differences |
| Mobile `tsc --noEmit` | 0 errors |
| Mobile `eslint` | 0 errors |
| Mobile `jest` | 55 passed, 14 suites (7 new in `notificationsFlow.test.tsx`) |
| Admin `lint` | 0 problems |
| Admin `vitest` | 21 passed |
| Admin `build` | Succeeded |

Live run against the development server with four synthetic members: three
interests made three notices without names; blocking the fourth member hid
their notice; acceptance told the sender; three views made one anonymous
notice; two messages made one notice without their text; another member could
not mark her notice read (404); turning a kind off was saved; a registered
device's token was not returned; the dashboard showed 1 pending interest, 1
connection, 2 profile views and 2 unread messages, and its unread notices and
recommended matches matched their lists. The delivery round sent 2 pushes
(mock) and skipped the rest with their reasons (no device, turned off,
blocked, already read); a second round sent nothing. On the phone (Realme,
Android): the dashboard, the notices list, opening a message notice (it went
to Chat) and notification settings (a change reached the database). The
synthetic data was removed afterwards.

On the phone the dashboard's three-column grid broke "Connections" across
lines; it now uses two columns. The notices screen's extra top space was
removed. Both changes were checked again with `tsc`, `eslint` and the notices
test.
