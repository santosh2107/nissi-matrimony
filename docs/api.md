# API

Interactive reference: `http://localhost:8000/docs` (OpenAPI, generated from the
code). This page covers what the generated reference does not.

- Base path: `/api/v1`
- Every response uses the envelope described in
  [architecture.md](architecture.md#standard-response-envelope).
- Every response carries an `X-Request-ID` header; the same ID is in the server log.

## Error codes

| Code | HTTP | Meaning |
|------|------|---------|
| `VALIDATION_ERROR` | 422 | Request failed validation; `details` lists the fields |
| `INVALID_OTP` | 400 | The code is wrong, expired, used, or locked after too many guesses |
| `UNAUTHORIZED` | 401 | Missing or invalid credentials, or the session has ended |
| `FORBIDDEN` | 403 | Signed in, but the role does not allow this |
| `ACCOUNT_SUSPENDED` | 403 | Correct credentials for a suspended account |
| `NOT_FOUND` | 404 | The resource does not exist |
| `PROFILE_NOT_APPROVED` | 403 | Sending an interest needs the member's own profile approved |
| `INTEREST_LIMIT_REACHED` | 403 | The member sent `INTEREST_DAILY_LIMIT` interests in the last 24 hours |
| `REPORT_LIMIT_REACHED` | 403 | The member filed `REPORT_DAILY_LIMIT` reports in the last 24 hours |
| `NOT_CONNECTED`, `NOT_SHARED` | 403 | Contact details or chat: not connected, or the member shares contact with nobody |
| `MEMBER_UNAVAILABLE` | 403 | Chat: the other member is suspended, deleted or blocked (a block is not revealed) |
| `ATTACHMENTS_DISABLED` | 403 | Chat attachments are turned off (`CHAT_ATTACHMENT_SCANNER=disabled`) |
| `PLAN_REQUIRED` | 403 | The member's membership does not include this (advanced filters, chat, contact access) |
| `VERIFICATION_LIMIT_REACHED` | 403 | The member submitted `VERIFICATION_SUBMISSIONS_PER_DAY` documents in the last 24 hours |
| `CONFLICT` | 409 | An account with this identifier already exists |
| `REGISTRATION_REQUIRED` | 409 | First Google sign-in: repeat with `registration` |
| `RATE_LIMITED` | 429 | Too many attempts; `details.retry_after` is in seconds |
| `SERVICE_UNAVAILABLE` | 503 | A required dependency is down |
| `HTTP_ERROR` | varies | Framework-level error, such as an unknown route |
| `INTERNAL_ERROR` | 500 | Unexpected failure; details are only in the server log |

## Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Liveness. Always 200 while the process runs; reports dependency status |
| GET | `/health/ready` | Readiness. 200 when Postgres and Redis are up, otherwise 503 |
| POST | `/auth/register` | Start registration by phone or email; sends a code |
| POST | `/auth/send-otp` | Send a sign-in code |
| POST | `/auth/resend-otp` | Replace the code of an open challenge |
| POST | `/auth/verify-otp` | Finish registration or OTP sign-in; returns tokens |
| POST | `/auth/login` | Member sign-in with a password |
| POST | `/auth/google` | Member sign-in with a Google ID token |
| POST | `/auth/refresh` | Exchange a refresh token for new tokens |
| POST | `/auth/forgot-password`, `/auth/reset-password` | Reset a password with a code |
| POST | `/auth/logout` | End this session, or all with `all_devices` |
| POST | `/auth/staff/login`, `/auth/staff/refresh` | Admin portal sign-in; refresh token in an HttpOnly cookie |
| GET | `/users/me` | The signed-in account |
| DELETE | `/users/me` | Delete the account; it cannot be restored. `erase_after` says when its data is erased |
| GET, PATCH | `/profiles/me` | The member's own profile. Created as an empty draft on first read. PATCH changes only the fields sent; `null` clears one |
| POST | `/profiles/me/submit` | Submit for approval. 422 with `details.missing` if required fields are empty |
| GET, PATCH | `/profiles/me/preferences` | Partner preferences |
| GET, PATCH | `/profiles/me/privacy`, `/privacy` | Who sees photos, contact details and income; `hide_profile`; `show_online_status`. Both paths are the same settings |
| GET | `/discovery/profiles` | Search. Filters, `sort` and `page`/`page_size` are query parameters; list filters repeat the key (`religions=A&religions=B`). Page 1 is kept in recent searches |
| GET | `/discovery/new` | Profiles approved in the last `DISCOVERY_NEW_PROFILE_DAYS` days, newest first |
| GET | `/discovery/nearby` | Profiles in the member's state and country, their city first. `meta.near` is `null` when the member has not given a state |
| GET, DELETE | `/discovery/history` | The member's recent searches; DELETE clears them |
| GET | `/profiles/{id}` | Another member's profile by its internal ID. 404 if it does not exist or the member may not see it |
| POST | `/profiles/{id}/view` | Record that the member opened the profile; counted once a day |
| GET, POST | `/saved-searches` | List or create named searches (`name`, `filters`) |
| PUT, DELETE | `/saved-searches/{id}` | Rename or change, or delete, one of the member's saved searches |
| GET | `/matches/recommended?page=&page_size=&only_new=` | The member's matches, best first, with `score` and `highlights` |
| GET | `/matches/daily` | Today's matches, chosen once a day; `meta.day` is the date |
| GET | `/matches/{id}/score` | Compatibility with one visible profile, factor by factor. 404 if the member may not see it |
| POST | `/matches/feedback` | `profile_id` and `action`: `good_match`, `not_interested` or `clear` |
| GET, PATCH | `/matches/preferences` | Which partner preferences are must-haves (`must_have`) |
| POST | `/interests` | Send an interest: `profile_id` |
| GET | `/interests/sent`, `/interests/received?status=&page=&page_size=` | The member's interests in one status (default `pending`), with the other member's card |
| PATCH | `/interests/{id}` | `action`: `accept` or `reject` (receiver), `withdraw` (sender). 409 unless pending |
| GET | `/connections` | Connected members, newest first |
| GET, POST | `/shortlist` | The member's shortlist; POST adds `profile_id` with an optional `note`, or updates the note |
| PATCH, DELETE | `/shortlist/{profile_id}` | Change the note, or remove (removing twice is fine) |
| GET | `/blocks` | Members the member blocked: name and profile ID only |
| POST, DELETE | `/blocks/{profile_id}` | Block or unblock; repeating either changes nothing |
| GET | `/reports/categories?kind=profile\|conversation` | Report reasons members can choose (`code`, `label`) |
| POST | `/reports` | Report a profile: `profile_id`, `reason` (a category code), optional `details`, `block` |
| GET | `/profiles/{id}/relationship` | Interest, connection and shortlist state with a profile, whether an interest can be sent and why not |
| GET | `/profiles/{id}/contact` | Phone and email, for a connection the member shares contact with |
| GET, POST | `/conversations` | The member's conversations, latest first, with `meta.unread_total`; POST `{profile_id}` opens the one with a connection |
| GET | `/conversations/{id}` | One conversation: profile card, last message, unread count, presence, `read_up_to_seq` |
| GET, POST | `/conversations/{id}/messages` | History, oldest first (`before_seq`, `after_seq`, `limit`); POST sends `client_message_id` with `body` and/or `attachment_id` (`meta.created` is false for a repeat) |
| POST | `/conversations/{id}/report` | Report a conversation: `reason`, optional `details`, `block` |
| PATCH | `/messages/{id}/read` | Mark this message and every earlier one read |
| DELETE | `/messages/{id}` | Delete a message for the member only |
| POST | `/attachments` | Upload a chat file (multipart `conversation_id`, `file`: JPEG, PNG, WebP or PDF); send it with `attachment_id` |
| GET | `/attachments/{id}/{full\|thumbnail}` | The file, through a signed link from the API. Not the envelope |
| WS | `/ws/chat` | Real-time chat; see below |
| POST | `/profiles/me/photos` | Upload a photo (multipart field `file`: JPEG, PNG or WebP) |
| PUT | `/profiles/me/photos/order` | Reorder photos: `photo_ids` lists every photo once |
| POST | `/profiles/me/photos/{id}/primary` | Make a photo the main one |
| DELETE | `/profiles/me/photos/{id}` | Delete a photo |
| GET | `/media/photos/{id}/{full\|thumbnail}` | The image file, through a signed link from the API. Returns JPEG, not the envelope |
| GET | `/admin/profiles?status=&page=&page_size=` | Staff: profiles in a status, longest waiting first; `meta` has the total |
| GET | `/admin/profiles/{id}` | Staff: the full profile with its status history |
| POST | `/admin/profiles/{id}/approve`, `/reject` | Staff: decide on a waiting profile. Rejection needs a `reason`, which the member sees |
| GET | `/verification/me` | Member: phone, email and identity verification, the latest request with its rejection reason, `can_submit`, accepted `document_types`. Never the documents |
| POST | `/verification/requests` | Member: send an identity document (multipart `document_type`, `front`, optional `back`; JPEG, PNG, WebP or PDF). 409 while one waits or once verified |
| GET | `/admin/verification?status=&page=&page_size=` | Verification staff: requests in a status, oldest waiting first |
| GET | `/admin/verification/{id}` | Verification staff: the request, the member, earlier requests and document links signed for this staff member (`VERIFICATION_URL_TTL_SECONDS`) |
| POST | `/admin/verification/{id}/assign`, `/approve`, `/reject` | Verification staff: take, approve, or reject with a `reason` the member sees |
| GET | `/admin/verification/documents/{id}?viewer=&expires=&signature=` | The decrypted document, through a signed link; the staff member's role is checked again and the view is logged. `Cache-Control: no-store`. Not the envelope |
| GET | `/admin/reports?kind=profile\|conversation&status=&page=` | Support staff: reports, oldest open first, with `open_reporters` and `flagged` |
| GET | `/admin/reports/{kind}/{id}` | Support staff: a report with the reported member's moderation history |
| POST | `/admin/reports/{kind}/{id}/assign` | Support staff: take a report |
| POST | `/admin/reports/{kind}/{id}/resolve` | Support staff: `resolution` (`dismiss`, `no_action`, `warn`, `suspend`) and a `note` |
| GET | `/admin/reports/conversation/{id}/messages` | Support staff: the conversation's latest `MODERATION_CONVERSATION_MESSAGES` messages. Each read is logged |
| GET | `/admin/members/{user_id}/moderation` | Support staff: a member's status, open reporters and actions |
| POST | `/admin/members/{user_id}/warn`, `/suspend`, `/reinstate` | Support staff: with a `reason`. Suspending signs the member out everywhere and closes their chat connections. Staff accounts are not handled here |
| GET | `/admin/deletion-requests?status=pending\|erased` | Support staff: closed accounts and when their data is erased |
| GET | `/admin/audit-logs?action=&target_type=&target_id=&actor=&page=` | Super admin: the audit log, newest first |
| GET | `/plans` | Plans on sale with their prices, what the free tier includes, and which search filters need `advanced_search` |
| GET | `/subscriptions/me` | The member's entitlements now, current and upcoming memberships, and past ones |
| POST | `/payments/orders` | `{plan_price_id, coupon_code?}`. The server prices the order and opens it with the provider; returns `provider_order_id` (and `provider_key` for Razorpay checkout) |
| GET | `/payments/orders/{id}` | Order status: `paid` (with the membership), `pending` or `failed` |
| POST | `/payments/orders/{id}/mock-checkout` | Development only (`PAYMENT_PROVIDER=mock`): stands in for the provider's page, returns a signed result. 404 when deployed |
| POST | `/payments/verify` | `{order_id, provider_payment_id, signature}` from checkout. Checked with the provider before anything unlocks; repeating it changes nothing |
| GET | `/payments/history`, `/payments/{id}/invoice` | The member's payments with refunds, and an invoice |
| POST | `/webhooks/{provider}` | Provider events (`razorpay`, or `mock` locally). No sign-in: the body's signature is checked (`X-Razorpay-Signature`, event id in `X-Razorpay-Event-Id`). Each event is applied once; a repeat returns `outcome: duplicate` |
| GET, POST | `/admin/plans` | Finance: plans with all prices and the free tier; create a plan (starts switched off) |
| PATCH | `/admin/plans/{id}` | Finance: name, description, order, on sale, features. Members who bought keep their features |
| POST | `/admin/plans/{id}/prices` | Finance: a price for a duration in `PLAN_DURATIONS`; it replaces the current one, which stays on record |
| PATCH | `/admin/plans/prices/{id}` | Finance: switch a price off or back on |
| GET, POST, PATCH | `/admin/coupons`, `/admin/coupons/{id}` | Finance: coupons (percent or amount off, optional plan, use limit, end date); switch on or off |
| GET | `/admin/payments?start=&end=&page=` | Finance: payments in a period; `meta.summary` totals collected, refunded and net |
| GET | `/admin/payments/orders?status=` | Finance: orders, including unpaid and failed ones |
| GET | `/admin/payments/{id}/invoice` | Finance: any invoice |
| POST | `/admin/payments/{id}/refunds` | Finance: `{amount_paise?, reason, end_subscription}`. Refunds through the provider up to what is left; a full refund ends the membership |
| POST | `/admin/subscriptions/{id}/cancel` | Finance: end a membership now without a refund, with a reason |
| GET | `/dashboard` | Member: profile completion and status, recommended and new matches, pending interests received and sent, connections, shortlist, profile views in the last `DASHBOARD_VIEWS_DAYS`, unread messages and notices, membership and verification. Each count comes from the list it summarises |
| GET | `/notifications?page=&page_size=&unread_only=` | Member: notices, newest first; `meta.unread` counts all unread ones |
| PATCH | `/notifications/{id}/read` | Member: mark one notice read |
| POST | `/notifications/read-all` | Member: mark every notice read; returns `marked` |
| GET, PUT | `/notification-preferences` | Member: every kind with its `in_app`, `push` and `email` choice (or the default); PUT `{preferences: [{kind, in_app?, push?, email?}]}` changes only the channels given |
| GET, POST | `/devices` | Member: devices registered for pushes; register or refresh `{token, platform}` (`android`, `ios`). The token is never returned. A token signed in on another account moves to it |
| DELETE | `/devices/{id}` | Member: stop pushes to a device (for example on sign-out) |
| GET | `/app-config` | No sign-in: the settings the app needs (`maintenance_message`, `banners_enabled`, `support_email`, `support_phone`, `min_app_version`) |
| GET | `/banners?placement=home` | Member: banners live now for the member's membership (free or premium), in order |
| GET | `/pages/{slug}` | No sign-in: a published page (`about`, `faq`, `terms`, `privacy`, `contact`); 404 until published |
| GET | `/master-data?category=&parent_id=` | No sign-in: active items of a list (`education`, `profession`, `religion`, `mother_tongue`, `state`, `city`); cities by their state's id |
| GET | `/admin/dashboard` | Staff: member, profile, verification, report and revenue figures, each section only for roles allowed to see it; `permissions` lists the caller's |
| GET | `/admin/users?q=&status=&kind=&page=&page_size=` | Staff: search accounts by email, phone, profile ID or account id; `kind` is `free`, `premium` or `staff` |
| GET | `/admin/users/{id}` | Staff: one account with profile status, membership, open reports and payment count |
| GET, POST | `/admin/staff` | Super admin: staff accounts; add one `{email, password, roles}` (staff roles only) |
| PUT | `/admin/staff/{id}/roles` | Super admin: replace a staff member's roles |
| POST | `/admin/staff/{id}/deactivate`, `/admin/staff/{id}/activate` | Super admin: `{reason}`. Deactivating signs them out everywhere. Not for one's own account or the last super admin |
| GET | `/admin/exports/{kind}?since=&until=` | Staff: a CSV file, not the envelope (`members`, `payments`, `reports`, `audit`) for a date range; each kind needs its own permission. 422 above `EXPORT_MAX_ROWS` |
| GET, PATCH | `/admin/settings` | Super admin: every setting with its value, default and limits; PATCH `{values: {key: value}}` changes only the keys given; the whole change is refused if one value is wrong |
| GET, POST | `/admin/banners` | Content staff: all banners; add one |
| PUT, DELETE | `/admin/banners/{id}` | Content staff: replace or remove a banner |
| GET | `/admin/pages` | Content staff: every page, published or not |
| PUT | `/admin/pages/{slug}` | Content staff: save a page `{title, body, is_published}`; each save adds a version |
| GET, POST | `/admin/master-data` | Super admin: a list's items, including switched-off ones; add an item (a city needs its state) |
| PATCH | `/admin/master-data/{id}` | Super admin: rename, reorder or switch an item off. Items are never deleted |
| GET, POST | `/admin/campaigns` | Campaign staff: campaigns, newest first; create one `{title, body, link, segment, scheduled_at?}` |
| POST | `/admin/campaigns/audience` | Campaign staff: how many members a segment reaches now |
| POST | `/admin/campaigns/{id}/cancel` | Campaign staff: cancel a campaign that has not started |
| GET | `/admin/notification-templates` | Campaign staff: the wording of each notice kind and its placeholders |
| PATCH | `/admin/notification-templates/{kind}` | Campaign staff: change a kind's title or body; only its placeholders are allowed |

Profile endpoints require the member role; `/admin/profiles` and
`/admin/verification` require `super_admin` or `verification_staff`;
`/admin/reports`, `/admin/members` and `/admin/deletion-requests` require
`super_admin` or `support_staff`; `/admin/audit-logs` requires `super_admin`; `/admin/plans`, `/admin/coupons`, `/admin/payments` and `/admin/subscriptions` require `super_admin` or `finance_staff`. From Sprint 11 the newer admin endpoints check a permission rather than a role (see [Admin panel and content](#admin-panel-and-content)). A member's profile is always found from
the signed-in account: no endpoint takes another member's profile ID.

### Discovery

Search results are cards, not whole profiles: name, age, height, marital
status, religion, mother tongue, place, qualification, occupation, main photo
(if the viewer may see it), `active_recently` and `is_new`. `meta` has `page`,
`page_size` and `total`. Results never include the member's own profile, or
profiles that are not approved, hidden, or of suspended or deleted accounts.
With `DISCOVERY_OPPOSITE_GENDER_ONLY`, only the other gender is listed.

- `sort`: `newest` (default), `recently_active`, `age_ascending`,
  `age_descending`.
- `page_size` is limited to `DISCOVERY_MAX_PAGE_SIZE`; `meta.page_size` shows
  the size used.
- `profile_id` finds one profile by its full ID, such as `NM100004`, in any case;
  the letters may be left out.
- `income_ranges` only matches incomes the member may see: shown to all
  members, or to connections when the two are connected.
- Unknown filters, and ranges whose upper value is below the lower, return
  422.
- A member may keep `SAVED_SEARCHES_MAX` saved searches (422 beyond that);
  names are unique per member, ignoring case (409).

### Matchmaking

Scores run from 0 to 100 and say how well stated preferences line up, not
whether a marriage would succeed. A score is `null` when nothing could be
compared. Each factor in `/matches/{id}/score` has an `outcome`: `match`,
`partial`, `no_match`, `not_stated` (the member has no preference) or
`missing` (the other profile lacks the detail); the last two do not count.

Lists are rebuilt when they are older than `MATCH_REFRESH_MINUTES` or the
member's own profile, preferences, privacy or must-haves change. Visibility
and "Not interested" are checked on every read, so such profiles drop out at
once. Must-have names are `age`, `height`, `marital_status`, `religion`,
`mother_tongue`, `location` and `diet`.

### Interests and connections

- An interest is `pending` until the receiver accepts or rejects it or the
  sender withdraws it; then it never changes. Other members get 404.
- Sending fails with 409 when an interest between the two is pending, they
  are connected, or the receiver declined the sender within
  `INTEREST_RESEND_AFTER_DAYS`. `/relationship` gives the same reason in
  `interest_blocked_by` before the member tries.
- Lists leave out members the viewer can no longer see (hidden, blocked,
  suspended or deleted).
- A block works both ways, everywhere: search, matches, profiles, photos,
  lists, interests and contact. Blocking a profile the member cannot see is
  allowed, so a member who was blocked first can still block or report.
- Report reasons are the codes from `GET /reports/categories` (staff manage
  the list; it starts with `fake_profile`, `inappropriate_content`,
  `harassment`, `scam`, `already_married`, `other`). An unknown or retired
  code is 422. A second open report on the same member is 409.

### Chat

- Only connected members chat. Every request and socket action checks it
  again, so a block or suspension stops the chat at once. Members outside a
  conversation get 404.
- Every message has a `seq`, increasing by one in its conversation; clients
  order by it and catch up with `after_seq`. `status` (`sent`, `delivered`,
  `read`) is set only on the member's own messages.
- `client_message_id` (8–64 letters, digits, `_`, `.`, `-`) is chosen by the
  app; repeating it returns the saved message. The same id in another
  conversation is 409.
- Socket `/api/v1/ws/chat`: the first frame must be
  `{"type": "auth", "token": "<access token>"}` within
  `CHAT_AUTH_TIMEOUT_SECONDS`, or the socket closes with code 4401 (also used
  when the session ends). Then the app sends `send` (`conversation_id`,
  `client_message_id`, `body`, `attachment_id`), `typing`, `read`
  (`conversation_id`, `seq`) and `ping` every 25 seconds. The server sends
  `ready`, `ack` (with the saved message), `message`, `receipt` (`status`,
  `up_to_seq`), `typing`, `error` (`code`, `message`, `client_message_id`)
  and `pong`.

### Verification and moderation

- Identity verification is optional and never asks for Aadhaar. Documents
  are encrypted at rest and appear in no member response; staff open them
  through links signed for one staff member, which expire after
  `VERIFICATION_URL_TTL_SECONDS` (2 minutes). They are deleted
  `VERIFICATION_DOCUMENT_RETENTION_DAYS` (30) after the decision; the decision
  stays.
- An approved request sets the member's `id_verified`, shown on profile cards
  and profiles.
- Suspending a member revokes every session, closes their chat sockets
  (`session_ended` event, close code 4401) and hides them everywhere other
  members look. Reinstating restores the account; the member signs in again.
- A member with open reports from `REPORT_FLAG_THRESHOLD` (3) different
  members is `flagged` in the report queue.
- Every staff decision, document view and message read is in the audit log.
  The database refuses to change or delete audit rows.
- Closed accounts are erased `ACCOUNT_ERASURE_AFTER_DAYS` (30) after the
  request by `python -m app.modules.moderation.retention`, which also deletes
  expired documents. Run it daily.

### Plans and payments

- Money is in paise (`amount_paise`). Prices include tax; invoices show the
  `INVOICE_TAX_PERCENT` (18%) part.
- Entitlements: `advanced_search`, `visibility_boost`, `chat`,
  `contact_access` and `interests_per_day` (0 = no limit). The free tier is
  `FREE_PLAN_FEATURES` plus `INTEREST_DAILY_LIMIT`; a paid membership adds to
  it and never takes anything away. Plans never override privacy or consent:
  contact details still need the other member's privacy setting, and chat
  still needs a connection.
- Sending a message or starting a conversation needs `chat`; reading old
  messages does not. Contact details need `contact_access`. Filters in
  `ADVANCED_SEARCH_FILTERS` need `advanced_search` (search and saved
  searches). Members with `visibility_boost` come first in the newest-first
  search order.
- A membership is valid from `starts_at` until `ends_at`. Buying the same plan
  again starts after the current period ends; a different plan starts at once.
- Only a payment the provider confirms (captured, for the order's amount and
  currency) activates a membership, once per order. A forged signature, a
  failed or pending payment, a wrong amount or a repeated event unlocks
  nothing.

### Dashboard and notifications

- Kinds: `interest_received`, `interest_accepted`, `message_received`,
  `profile_viewed`, `new_matches`, `verification_approved`,
  `verification_rejected`, `payment_received`, `subscription_expiring`.
- A notice has a `title`, `body` and `deep_link` (a path in the app, such as
  `chat/<conversation id>`, `matches` or `payments`). It never names the
  member who caused it and never holds message text, contact details or
  documents. Profile views are anonymous, at most one notice a day.
- The same happening is told once: a repeated request, event or webhook adds
  nothing. Messages in one conversation make one notice until it is read.
- Notices from a member either side has blocked are hidden and never pushed.
- Defaults: in-app and push on for every kind; email on for the kinds in
  `NOTIFY_EMAIL_DEFAULT_KINDS` (verification, payment, membership ending).
- Pushes and emails are sent by a worker and retried on the
  `NOTIFY_RETRY_MINUTES` schedule; the member's choices and blocks are checked
  again just before sending.

### Admin panel and content

- Each staff role has a fixed set of permissions (`admin/permissions.py`).
  Super admin: all. Verification staff: dashboard, member lookup, profiles,
  verification. Support staff ("content" and "campaign" staff above):
  dashboard, member lookup, reports and member actions, banners, pages,
  campaigns, templates, member and report exports. Finance staff: dashboard,
  revenue, member lookup, billing, payment exports. Settings, master lists and
  staff are for super admins only.
- Settings take their default from the environment until a super admin
  changes them; values are checked against each setting's type and range.
- Exports are CSV files (`text/csv`, not the envelope), leave out names and
  contact details, escape cells a spreadsheet would read as a formula, and are
  recorded in the audit log.
- A campaign is sent as an `announcement` notice, once per member
  (`campaign:<id>`), by the notifications worker in batches of
  `CAMPAIGN_SEND_BATCH`, and only to members who keep that kind switched on.
  The `campaigns_enabled` setting pauses sending.

### Photo links

Photo URLs in responses are relative to the API base URL and expire after
`MEDIA_URL_TTL_SECONDS` (10 minutes by default). Each link is signed for one
viewer, and the server checks that viewer's access again when it is opened, so
hiding a profile or photo takes effect at once. Links stay the same for a few
minutes, so clients can cache images.

### Profile status

`draft` → `pending_approval` (submitted) → `approved` or `rejected`. A rejected
profile can be edited and submitted again. Editing the details or photos of an
approved profile sends it back to `pending_approval` when
`PROFILE_APPROVAL_MODE=manual`; preferences and privacy changes do not. With
`automatic`, submitting approves the profile and its photos at once.

## Authentication

Send `Authorization: Bearer <access_token>`. Access tokens last 15 minutes.

- **Codes come first, accounts second.** `/auth/register` stores nothing on the
  account until `/auth/verify-otp` succeeds. The details are bound to that one
  code, so nobody can attach a password to an identifier they do not control.
- **Responses do not reveal accounts.** Registering an existing identifier, or
  requesting a code for an unknown one, returns a normal challenge. The owner of
  an existing account is told by message to sign in instead.
- **Refresh tokens are single-use.** Using one again more than 10 seconds later
  revokes the whole session. Clients must share one refresh between requests.
- **Sessions are checked on every request**, so sign-out, suspension and role
  changes apply at once.
- **Staff and members sign in separately.** Staff cannot use a code or Google.

## Health checks

Use `/health/ready` to decide whether to send traffic to an instance, and
`/health` to decide whether to restart it: restarting the API does not repair a
database outage.
