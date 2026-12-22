# Sprint 11 — Admin panel and reports

**Status:** Approved (22 December 2026). The defaults below stay as built until
they are discussed with the client.
**Scope:** SRS Sprint 11. Endpoints are in
[api.md](../api.md#admin-panel-and-content). Earlier sprints already built the
profile approval, verification, report, audit and billing pages; this sprint
adds the rest of the admin panel and the content the app shows.

## Added

| Area | What was added |
|------|----------------|
| Permissions | Each staff role has a fixed set of permissions in code (`admin/permissions.py`); every admin endpoint checks one. Super admin has all. Verification staff: dashboard, member lookup, profiles, verification. Support staff: dashboard, member lookup, reports and member actions, content, campaigns, member and report exports. Finance staff: dashboard, revenue, member lookup, billing, payment exports |
| Dashboard | `GET /admin/dashboard`: members (total, new and active in the last `ANALYTICS_ACTIVE_DAYS` (30), premium now), approved and pending profiles, pending verifications, open reports, revenue (all time, the same recent period, refunded). Each staff member sees only the sections their role allows; the list of their permissions comes back with it |
| Members | Search by email, phone, profile ID (`NM…`) or account id; filter by status and kind (free, premium, staff). A member's page shows the account, profile status, membership, open reports and payment count, with warn, suspend and reinstate (each asks for a reason and is confirmed) |
| Staff | Super admins list staff, add a staff account (roles are staff roles only), change roles, deactivate (signs them out everywhere) and reactivate. Nobody can change their own account, and the last active super admin cannot be removed |
| Settings | Settings with their defaults from the environment, changed in the admin panel and kept in `platform_settings`: matching weights, age tolerance, daily and recommended match counts, banners on or off, campaigns on or off, a maintenance notice, support email and phone, oldest app version allowed. Each value is checked against its type and range; matching picks up a change at once |
| Content | Text banners for the home screen (info or promo, for all, free or premium members, start and end time, order, optional link into the app). Information pages: About us, FAQs, Terms of use, Privacy policy, Contact us; each save adds a version and only published pages reach the app. Master lists: education, profession, religion, mother tongue, state, city (each city belongs to a state); items are renamed, reordered or switched off, never deleted |
| Campaigns | A notice sent to a segment of members (gender, free or premium, active within N days, states), now or at a set time. The audience size is shown before sending; it can be cancelled until it starts. It is sent in batches of `CAMPAIGN_SEND_BATCH` (500) by the notifications worker, once per member (`campaign:<id>`), and respects each member's choice for "News from Nissi Matrimony". Switched off by the `campaigns_enabled` setting |
| Templates | The wording of each notice kind is edited in the admin panel; only that kind's placeholders are allowed |
| Exports | CSV of members, payments, reports or the audit log for a date range, each needing its own permission. Names and contact details are left out; cells that a spreadsheet would read as a formula are escaped. More than `EXPORT_MAX_ROWS` (50 000) rows is refused. Every export is written to the audit log |
| Audit | Staff changes, settings, banners, pages, master lists, campaigns, templates and exports are all recorded with `audit.record` |
| Mobile | Home shows the maintenance notice and live banners (a banner's link opens its screen). Profile › Help & information opens the five pages; Contact us shows the support email and phone. Announcements appear in Notifications and open their link. Loading, empty, missing and error states on each |
| Admin panel | New pages: Dashboard (figures), Members, Staff, Settings, Banners, Pages, Master data, Campaigns, Templates, Exports. The sidebar and routes follow the staff member's roles; the old "coming soon" page is gone |
| Database | Migration `0012`: `platform_settings`, `banners`, `cms_pages`, `master_data` (with starter lists), `notification_campaigns`, and the `announcement` notice kind |

## Defaults to confirm

- Who may do what: support staff manage banners, pages and campaigns; only
  super admins manage master lists, settings and staff.
- Exports leave out names, emails and phone numbers.
- An export is limited to 50 000 rows.
- "Active" means signed in within the last 30 days.
- The starter master lists (religions, mother tongues, education, professions,
  30 states) are placeholders for the client's own lists.
- Banners are text only, with no images.

## Still needed

- The client's own master lists, page text (Terms of use and Privacy policy in
  particular) and support contact details.
- The app's profile forms still use their own lists; moving them to the
  master lists, and making the app refuse versions older than
  `min_app_version`, are left for Sprint 12.
- The notifications worker that sends campaigns needs to be scheduled where
  the app is deployed (Sprint 12).

## Verification (22 December 2026)

Run on Windows without Docker, against Postgres 16.15 and Redis 7.4.11.

| Check | Result |
|-------|--------|
| Backend `ruff check .` | All checks passed |
| Backend `pytest` | 271 passed (15 new in `test_admin.py`) |
| Migration `0012` | upgrade, downgrade, upgrade, `alembic check`: no differences |
| Mobile `tsc --noEmit` | 0 errors |
| Mobile `eslint` | 0 errors |
| Mobile `jest` | 61 passed (6 new in `contentFlow.test.tsx`) |
| Admin `lint` | 0 problems |
| Admin `vitest` | 34 passed (11 new in `Admin.test.tsx`, 3 in `Dashboard.test.tsx`) |
| Admin `build` | Succeeded |

Live run against the development server with synthetic staff and members
(60 checks, all passed): each role saw only its dashboard sections and members
and other staff were refused; search found members by email and profile ID; a
setting out of range was refused; only the live banner for all members
reached the app; an unpublished page returned 404; a duplicate city was
refused; a campaign to brides reached the bride and not the groom, and a
second run sent nothing; the members export held no emails and support staff
could not export payments; a deactivated finance account was signed out; all
eight new audit actions were recorded. On the phone (Realme, Android): the
maintenance notice and the promo banner on Home ("See plans" opened Premium),
the announcement in Notifications (it opened About us), and the Help &
information pages (FAQs showed "not available yet", Contact us showed the
support email). The synthetic data was removed afterwards; its audit rows
remain, because audit rows cannot be changed.

On the phone, a banner or notice link into the Profile tab, opened before
that tab had been visited, left the screen with no way back. Links into the
Profile tab now keep Profile underneath (`initial: false`); checked on the
phone and with `tsc`, `eslint` and `jest`.
