# Sprint 6 — Interests and Connections

**Status:** Approved (22 December 2026). The defaults below stay as built until
they are discussed with the client.
**Scope:** SRS Sprint 6. Endpoints and rules are in [api.md](../api.md).

## Added

| Area | What was added |
|------|----------------|
| Interests | Send, accept, decline and withdraw. States: pending, then accepted, declined (`rejected`) or withdrawn. Only a pending interest changes, and only the right member may change it: the receiver accepts or declines, the sender withdraws |
| Duplicates | One pending interest between two members, whichever way it was sent. A database index enforces it as well as the code. No interests to oneself |
| Limits | Interests per 24 hours (`INTEREST_DAILY_LIMIT`, 10). After a decline, the sender waits `INTEREST_RESEND_AFTER_DAYS` (30) before sending to that member again. Withdrawn interests can be sent again |
| Who can send | Only members with an approved profile, to profiles they can see. The receiver must be able to see the sender too, so a hidden profile cannot send. With `DISCOVERY_OPPOSITE_GENDER_ONLY`, only to the other gender |
| Connections | Accepting creates one connection for the pair. A unique pair constraint and locks keep parallel accepts from creating two |
| "Connections only" | Photos, income and contact details that a member shows to connections are now seen by their connections. Before this sprint nobody saw them |
| Contact | `GET /profiles/{id}/contact` gives a connection the phone and email, if the member shares contact with connections |
| Shortlist | Add (with an optional note), change the note, remove, and list. Only the member sees their shortlist. Up to `SHORTLIST_MAX` (200) |
| Block | Works both ways: neither member sees the other in search, matches, profiles or lists, and neither can send an interest. Blocking ends their connection, closes pending interests between them and removes the profile from the blocker's shortlist. Unblocking does not restore the connection |
| Report | Report a profile with a reason and optional details, optionally blocking at the same time. One open report per member and profile; `REPORT_DAILY_LIMIT` (10) per 24 hours. Staff handle reports in Sprint 8 |
| Eligibility | `app/modules/connections/eligibility.py`: whether two members may communicate (both active members, no block, connected) and whether one may see the other's contact. Chat (Sprint 7) and plans (Sprint 9) will use it |
| Events | `app/core/events.py`: interest sent, accepted, declined and withdrawn, and profile reported are published after the change is saved. They carry only ids. Notifications (Sprint 10) will subscribe |
| Mobile | The Interests tab: Received, Sent, Connected and Shortlist, with status filters and accept, decline and withdraw buttons. Profile details have send interest, withdraw, accept or decline, contact details once connected, shortlist, report and block (with a confirmation). Profile › Blocked members lists blocked members and unblocks them |
| Database | Migration `0007_connections`: `interests`, `connections`, `shortlisted_profiles`, `blocked_users`, `user_reports` |

## Defaults to confirm

These are the "free interest limit" and "blocking behaviour" decisions in the
tracker. Each limit is a setting.

- 10 interests in any 24 hours (rolling, not reset at midnight); withdrawing
  does not give one back. Paying members' limits come with plans in Sprint 9.
- After a decline, 30 days before the same member can be sent another interest.
- A block works both ways and ends the connection. The blocked member is not
  told; to them the blocker looks like any unavailable profile.
- Unblocking does not restore the connection.
- A connected member sees the other's phone and email, unless that member
  chose "nobody" for contact details in Privacy. Plans may later make this a
  paid feature.
- Members can shortlist up to 200 profiles, and file up to 10 reports a day.

## Verification (22 December 2026)

Run on Windows without Docker, against Postgres 16.15 and Redis 7.4.11.

| Check | Result |
|-------|--------|
| Backend `ruff check .` | Clean |
| Backend `pytest` | 164 passed (22 new) |
| Mobile `tsc --noEmit`, `eslint` | No errors |
| Mobile `jest` | 36 passed in 10 suites (5 new). In one run the existing authFlow test "a saved session opens the app" failed; it passed alone and in the next full run |
| Admin `oxlint`, `tsc` and `vite build` | No errors; build succeeds (no admin changes this sprint) |
| Admin `vitest` | 8 passed |
| `alembic check` after `upgrade head` | No differences; the migration also downgrades and upgrades again |

The backend tests check:

- the whole interest flow, the events it publishes, and every list;
- that only the receiver accepts or declines and only the sender withdraws,
  that other members get 404, and that answered interests cannot change;
- duplicate, crossing and self interests;
- the wait after a decline, and resending after withdrawing;
- the daily limit and "no limit";
- who may send: approved profile, visible to the receiver, gender rule, staff;
- that accepting fails if the sender's profile is no longer visible;
- that connections see connections-only photos, income and contact, in
  profiles, cards and search filters;
- communication eligibility, including suspended accounts and blocks;
- blocks hiding both members everywhere and ending connection, pending
  interests and shortlist entries;
- shortlist privacy, notes and limit;
- reports, duplicates, the daily limit and report-and-block;
- concurrency, with real commits in parallel sessions: crossing interests
  leave one pending; three parallel accepts make one connection; accept and
  withdraw racing have one winner; parallel sends keep to the daily limit.

On a Realme RMX3867 (Android 16), against the local API, with three synthetic
profiles and a test member:

- Received showed the interest from one profile; accepting it moved her to
  Connected, next to the profile already connected.
- The connected profile showed "You are connected" and its phone and email.
- Shortlisting worked; blocking asked for confirmation, went back to the
  list, and the blocked profile left Connected, Shortlist and Discover.
- Sending an interest showed "Waiting for a reply"; withdrawing worked.
- A report with the reason "Fake profile" was saved as an open report.
- Profile › Blocked members listed the blocked profile; Unblock removed it.
- The database matched: one connection, one block, the interests accepted
  and withdrawn, an empty shortlist.

The test accounts, their data and their cache key were deleted afterwards.

## Not verified

- **Docker Compose and CI:** Docker is not installed on the development
  machine.
- **Notifications:** events are published and logged; nothing sends them to
  members until Sprint 10.

## Known limitations

- Staff cannot see or act on reports yet; that is Sprint 8 (safety). Report
  reasons are a fixed list until report categories arrive then.
- There is no way to end a connection except blocking.
- After a report form is sent, the thank-you note appears above the buttons;
  on a long profile the member may need to scroll up to see it.
- Recommendations still include members the viewer is connected to.
