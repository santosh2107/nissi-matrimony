# Sprint 8 — Verification, privacy and safety

**Status:** Approved (22 December 2026). The defaults below stay as built until
they are discussed with the client.
**Scope:** SRS Sprint 8. Endpoints are in [api.md](../api.md). No identity
provider is chosen and no legal review has been done; both are deferred, as
the SRS allows. Aadhaar is never asked for.

## Added

| Area | What was added |
|------|----------------|
| Verification status | `GET /verification/me` shows whether the mobile number and email are verified (an identifier is stored only after a code proves it), the identity status, the reason for a rejection, and whether the member can send a document |
| Identity documents | Optional. Passport, driving licence, voter ID, PAN card or another government ID; front and optional back; JPEG, PNG, WebP or PDF up to `VERIFICATION_DOCUMENT_MAX_BYTES` (8 MB). Photos are re-encoded, which drops location and camera data. One request can wait at a time; `VERIFICATION_SUBMISSIONS_PER_DAY` (3) a day. After a rejection the member can send another |
| Private storage | Documents are encrypted (Fernet: AES with an HMAC) under `VERIFICATION_ENCRYPTION_KEY`, which must differ from `JWT_SECRET`. Staging and production refuse to start with the example key. No member response ever includes a document or its link |
| Staff review | Verification staff see a queue, take a request, and approve or reject it with a reason the member sees. Document links are signed for that staff member and expire after `VERIFICATION_URL_TTL_SECONDS` (2 minutes); when opened, the staff member's account and role are checked again, the view is logged, and the response is `no-store` |
| Badge | Approval marks the member as ID verified. Profile cards, profiles and matches show "ID verified" |
| Retention | Documents are deleted `VERIFICATION_DOCUMENT_RETENTION_DAYS` (30) after the decision; the decision is kept. Closed accounts are erased `ACCOUNT_ERASURE_AFTER_DAYS` (30) after the request: photos, chat files, documents and every row that belongs to the account. `python -m app.modules.moderation.retention` does both; run it once a day |
| Report categories | Report reasons are a table (`report_categories`) instead of a fixed list, seeded with the six reasons from Sprint 6. The app loads them from `GET /reports/categories`, so staff can add or retire reasons without an app release |
| Report handling | Support staff see profile and conversation reports, oldest open first, take one, and close it: dismiss, no action, warn, or suspend, with a note. The reported member's earlier actions are shown |
| Suspicious activity | A member with open reports from `REPORT_FLAG_THRESHOLD` (3) different members is flagged in the queue. Existing limits stay: reports, interests, messages, uploads and sign-in attempts per hour or day |
| Suspension | Suspending revokes every session, closes the member's live chat connections, and hides the member from search, matches, profiles, interests and chat at once. Reinstating restores the account. Staff accounts cannot be suspended this way |
| Conversation reports | Staff can read the latest `MODERATION_CONVERSATION_MESSAGES` (50) messages of a reported conversation, only by asking for them; each read is logged |
| Audit log | Every staff decision (profile approve and reject, verification, reports, warnings, suspensions), document view, message read and account erasure is recorded, with the staff member, target and IP address. A database trigger refuses any change or deletion. Super admins can search it |
| Account deletion | `DELETE /users/me` now records a deletion request with its erasure date (`account_deletion_requests`); support staff can list them |
| Privacy fix | "Active recently" on cards and profiles, and the "Recently active" order, now respect "Show connections when I am online". Before, a member who turned it off was still shown as active recently |
| `/privacy` | The privacy settings are also at `GET/PATCH /privacy`, the path the SRS names |
| Mobile | Profile › Verification: what is verified, the identity status, the rejection reason, and a form to pick the document type and photos and send them. Report forms load their reasons from the API. Cards and profiles show "ID verified" |
| Admin | Verification queue and review (documents shown from their short-lived links, approve, reject with reason, earlier requests). Reports queue (profile and conversation, flagged members) and decision page (assign, outcome with note, recent messages on request, moderation history, reinstate). Audit log with search. The sidebar and routes follow the staff member's roles |
| Database | Migration `0009`: `verification_requests`, `verification_documents`, `report_categories`, `moderation_actions`, `audit_logs` (append-only trigger), `account_deletion_requests`, `users.id_verified_at`, and staff handling columns on `user_reports` and `conversation_reports` |

## Permissions

| Role | Can |
|------|-----|
| Verification staff | Profile approval, identity verification |
| Support staff | Reports, warnings, suspensions, deletion requests |
| Super admin | Everything above, and the audit log |
| Finance staff | Nothing here (Sprint 9) |

## Defaults to confirm

This is the "identity verification policy and document retention" decision in
the tracker. Each number is a setting.

- Identity verification is optional; Aadhaar is not offered. Passport, driving
  licence, voter ID, PAN card or another government ID.
- Documents are deleted 30 days after staff decide.
- Closed accounts are erased 30 days after the request.
- Three different members reporting someone flag them for staff.
- Support staff may read the last 50 messages of a reported conversation;
  every read is logged.
- A warning is recorded for staff only; members are told once notifications
  exist (Sprint 10).

## Verification (22 December 2026)

Run on Windows without Docker, against Postgres 16.15 and Redis 7.4.11.

| Check | Result |
|-------|--------|
| Backend `ruff check .` | Clean |
| Backend `pytest` | 211 passed (25 new) |
| Mobile `tsc --noEmit`, `eslint` | No errors |
| Mobile `jest` | 43 passed in 12 suites (2 new) |
| Admin `oxlint`, `tsc` and `vite build` | No errors; build succeeds |
| Admin `vitest` | 16 passed (8 new) |
| `alembic check` after `upgrade head` | No differences; the migration also downgrades and upgrades again |

The backend tests check:

- member verification status, a submission, and that no document or link
  appears in the member's response; one waiting request at a time;
- that documents are stored encrypted, without the original metadata;
- that files and document types are checked (no Aadhaar);
- roles: members cannot review, support staff cannot see verification,
  verification staff cannot see reports, only super admins read the audit log;
- that a document link works only for its staff member, expires, and stops
  working when the staff member loses the role; that each view is logged;
- reject with reason, resubmit, approve, and the badge on the profile;
- the daily submission limit; document deletion after the retention period;
- that the database refuses to change or delete audit rows;
- report categories from the table; retired or wrong-kind codes refused;
- the report queue, flagging at the threshold, warn, dismiss, suspension from
  a report and directly, and reinstating;
- that a suspended member is signed out, closed out of chat, and gone from
  search, profiles, interests, chat and matches;
- conversation reports, and that reading the messages is logged without the
  text;
- profile decisions in the audit log;
- erasure of a closed account after the waiting period: files, profile,
  conversation and user removed; the deletion record and audit entry kept;
- hidden activity: not shown on cards or profiles and not used for ordering;
- `/privacy`; and that member APIs never carry document links.

Against the running dev server, a script signed in as two members and three
staff accounts and, over HTTP: loaded report categories; sent a document;
confirmed support staff could not see it; opened it as verification staff
(200, `no-store`); rejected it with a reason the member then saw; reported a
member; confirmed verification staff could not see reports; suspended the
member from the report, after which her session returned 401, her profile 404
and her password sign-in `ACCOUNT_SUSPENDED`; and read the audit log as super
admin (support staff got 403).

On a Realme RMX3867 (Android 16), signed in as that test member, Profile ›
Verification showed the mobile number not verified, the email verified, the
identity not verified with the reason "The photo is too dark to read", and
the form with the five document types.

The test accounts, their documents, reports, moderation actions, audit rows
and cache key were deleted afterwards. The audit trigger was disabled only for
that cleanup of synthetic rows and enabled again.

## Not verified

- **Docker Compose and CI:** Docker is not installed on the development
  machine. Both now pass `VERIFICATION_ENCRYPTION_KEY`.
- **Choosing photos on the phone:** the document form was seen on the phone,
  but sending from the gallery was tested in jest and over HTTP, not by hand.
- **Admin pages in a browser:** covered by vitest and the HTTP script; not
  clicked through by hand this sprint.
- **The retention job on a schedule:** it is a command; no scheduler is set up
  yet.

## Known limitations

- No identity provider or automatic document check: staff decide by eye.
- Changing `VERIFICATION_ENCRYPTION_KEY` makes earlier documents unreadable;
  key rotation is not built yet.
- Members are not told about a warning, suspension or verification decision
  except in the app's Verification screen; notifications are Sprint 10.
- Staff cannot yet add or retire report categories in the admin panel; it is
  a database change for now.
- "Complaints" other than reports (support tickets) are not built; the SRS
  lists them with staff queues and they fit Sprint 11 (Admin).
