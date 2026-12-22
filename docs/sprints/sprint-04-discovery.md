# Sprint 4 — Search and Discovery

**Status:** Approved (22 December 2026). The defaults below stay as built until
they are discussed with the client.
**Scope:** SRS Sprint 4. Endpoints and rules are in [api.md](../api.md).

## Added

| Area | What was added |
|------|----------------|
| Search | Filters for age, height, marital status, religion, mother tongue, country, state, city, qualification, occupation, diet, smoking, drinking, income and "with a photo"; search by profile ID |
| Lists | All profiles, new profiles (approved in the last 30 days) and profiles near the member |
| Sorting and paging | Newest, recently active, youngest and oldest first; pages of 20 in the app, at most 50 a page from the API |
| Profile detail | Another member's profile with its photos, within their privacy settings |
| Views | Each opened profile is recorded once per viewer per day, with a count |
| Saved searches | Up to 10 named searches a member can run again, rename or delete |
| Recent searches | The member's last 20 different searches, which they can clear |
| Activity | `last_active_at` on the account, updated on sign-in and token refresh at most every 10 minutes |
| Mobile | Discover tab: results with load more and pull to refresh, profile ID search, All / New / Near me, a Filters screen, saved and recent searches, and the profile detail |
| Database | Migration `0005_discovery`: `profile_views`, `saved_searches`, `search_history`, `users.last_active_at` and search indexes |

## What a member never sees

`discoverable_condition` in `app/modules/profiles/visibility.py` decides which
profiles appear, and the profile detail uses the same rules as before:

- The member's own profile; profiles that are not approved; hidden profiles;
  accounts that are suspended or being deleted.
- Contact details, which are never listed or shown in discovery.
- Exact location: only city, state and country, as the member typed them.
- Income, unless the owner shows it to all members. The income filter only
  matches incomes shown to all members, so a search cannot reveal a hidden
  income.
- Photos the owner shows to connections only, and photos not yet approved.
- When a member was last active: cards say only "Active recently".

A profile that a member may not see returns 404, the same as one that does not
exist.

## Defaults to confirm

The client has not yet decided these. Each one is a setting, so it can change
without code changes.

- Members see only profiles of the other gender
  (`DISCOVERY_OPPOSITE_GENDER_ONLY=true`).
- "Near me" means the same state and country as the member's profile, with
  their own city first. It does not use the phone's location or a distance.
- "New" means approved in the last 30 days (`DISCOVERY_NEW_PROFILE_DAYS`).
- "Active recently" means signed in or used the app in the last 7 days
  (`DISCOVERY_ACTIVE_DAYS`).
- Any active member may search, even before their own profile is approved.
- Limits: 10 saved searches (`SAVED_SEARCHES_MAX`), 20 recent searches
  (`SEARCH_HISTORY_MAX`), 50 results a page (`DISCOVERY_MAX_PAGE_SIZE`).

## Verification (22 December 2026)

Run on Windows without Docker, against Postgres 16.15 and Redis 7.4.11.

| Check | Result |
|-------|--------|
| Backend `ruff check .` | Clean |
| Backend `pytest` | 121 passed (21 new) |
| Mobile `tsc --noEmit`, `eslint` | No errors |
| Mobile `jest` | 28 passed in 8 suites (5 new) |
| Admin `oxlint`, `tsc` and `vite build` | No errors; build succeeds (no admin changes this sprint) |
| Admin `vitest` | 8 passed |
| `alembic check` after `upgrade head` | No differences |

The backend tests cover each exclusion above, the gender setting, every filter
including birthday boundaries for age, profile ID search, `%` and `_` in text
filters matched as plain characters, stable paging and the page size limit, sorting, card and
detail privacy, views counted once a day, saved searches (limits, duplicate
names, another member's search returns 404), search history, staff and
anonymous access, and that a page of 12 results takes no more database queries
than a page of 2.

On a Realme RMX3867 (Android 16), against the local API, with six synthetic
approved profiles and a test member in Kochi, Kerala:

- All profiles listed 6, with the New and Active recently badges.
- Near me listed the 4 profiles in Kerala, Kochi first. New listed 3.
- Searching "nm100004" in lower case found that profile; its detail showed
  every section and hid its income, and one view was recorded.
- Age 26 to 30 in Kerala listed the 3 matching profiles.
- That search was saved, run again from Saved searches and deleted after
  confirmation; recent searches listed both searches.

The test accounts and their data were deleted afterwards.

Fixed during this check: after clearing the filters, the profile ID box still
showed the old ID. It now follows the active search, and IDs are sent in
capitals.

## Not verified

- **Docker Compose and CI:** Docker is not installed on the development
  machine.
- **Speed with many profiles:** the tests check the number of queries, not
  timings on a large database.

## Known limitations

- There is no verification filter yet: identity verification is Sprint 8.
- Blocking is Sprint 6. `discoverable_condition` is where blocked members will
  be excluded.
- Views are recorded, but "who viewed my profile" is not shown yet; it is a
  premium feature in the SRS (Sprint 9), as are any search limits.
- Text filters (religion, mother tongue, places) match what members typed,
  ignoring case. Fixed lists of values come with the admin panel in
  Sprint 11.
- "Near me" depends on members typing the same state name.
