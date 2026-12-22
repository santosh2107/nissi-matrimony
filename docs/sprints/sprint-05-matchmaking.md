# Sprint 5 — Matchmaking and Recommendations

**Status:** Approved (22 December 2026). The defaults below stay as built until
they are discussed with the client.
**Scope:** SRS Sprint 5. Endpoints and rules are in [api.md](../api.md).

## Added

| Area | What was added |
|------|----------------|
| Engine | A rule-based compatibility score from 0 to 100, with a reason for every factor. It is deterministic: the same profiles always get the same score |
| Must-haves | Preferences that leave a profile out entirely. Members choose which ones; both sides' must-haves are respected |
| Recommendations | The member's best matches, ranked by score, with paging and a "new profiles only" view |
| Daily matches | Up to 10 matches chosen once a day, avoiding profiles shown in the last 14 days |
| Explanation | For any profile the member can see: the score, each factor's result and reason, and a note that the score does not predict a successful marriage |
| Feedback | "Good match" and "Not interested"; the second keeps the profile out of recommendations. Both can be taken back, and are stored for future ranking |
| Preferences | Partner preferences gained qualifications, occupations, smoking and drinking |
| Caching | Lists are stored in PostgreSQL; Redis marks them fresh for 60 minutes and is cleared when the member's own details change |
| Scheduled job | `python -m app.modules.matchmaking.jobs daily` prepares daily matches for recently active members |
| Mobile | The Home tab now shows matches (Best matches / Today / New) with score badges and reasons; profile details show the explained score and feedback buttons; a Must-haves screen; the new preference fields |
| Database | Migration `0006_matchmaking`: `match_preferences`, `match_scores`, `match_recommendations`, `recommendation_feedback`, and the new partner preference columns |

## How a score is worked out

1. **Mandatory filters first.** Only profiles that discovery would show are
   considered: approved, active, not hidden, the other gender, and not marked
   "Not interested". Then the member's must-haves, and the other person's
   must-haves, must be met. A must-have counts only if that preference is
   filled in; a profile missing the detail does not meet it.
2. **Weighted factors.** Each factor compares what one member wants with what
   the other's profile says:

   | Factor | Weight | Compares |
   |--------|--------|----------|
   | Age | 15 | Age against the preferred range; up to 2 years outside counts half |
   | Height, marital status, religion, mother tongue | 10 | Share of these preferences met |
   | Location | 15 | City, state or country against preferred places |
   | Education | 10 | Preferred words found in the qualification |
   | Profession | 10 | Preferred words found in the occupation |
   | Lifestyle | 15 | Share of diet, smoking and drinking preferences met |
   | Hobbies | 10 | Hobbies in common |
   | What they are looking for | 15 | How well the member fits the other person's preferences |

3. **Missing data is left out, and labelled.** A factor with no preference
   ("No preference") or with the detail missing from the other profile
   ("Not given") does not count. The score is the points earned divided by
   the weights that could be compared, so filling in fewer details neither
   helps nor hurts. With nothing to compare, there is no score.

The other person's preferences are only summarised ("You fit most of what
they are looking for"), never listed. Income is not used.

## Defaults to confirm

Each is a setting, so it can change without code changes.

- The weights above (`MATCH_WEIGHT_*`). The SRS example has 7 factors adding
  to 100; height, marital status, religion and mother tongue were added as a
  factor of their own, so the others were reduced to keep the total at 100.
- Default must-haves are marital status and religion
  (`MATCH_DEFAULT_MUST_HAVE`); members can change their own.
- The other person's must-haves are respected too
  (`MATCH_RESPECT_THEIR_MUST_HAVE=true`).
- 100 recommendations kept per member, rebuilt at most every 60 minutes
  unless their details change; up to 10 daily matches; no repeats within
  14 days unless there is nothing new; the day changes at midnight India
  time (`MATCH_DAY_UTC_OFFSET_MINUTES=330`).

## Verification (22 December 2026)

Run on Windows without Docker, against Postgres 16.15 and Redis 7.4.11.

| Check | Result |
|-------|--------|
| Backend `ruff check .` | Clean |
| Backend `pytest` | 142 passed (21 new) |
| Mobile `tsc --noEmit`, `eslint` | No errors |
| Mobile `jest` | 31 passed in 9 suites (3 new) |
| Admin `oxlint`, `tsc` and `vite build` | No errors; build succeeds (no admin changes this sprint) |
| Admin `vitest` | 8 passed |
| `alembic check` after `upgrade head` | No differences; the migration also downgrades and upgrades again |

The backend tests check:

- fixed profiles always get the same, hand-worked scores;
- rounding, and how missing details are handled;
- must-haves in both directions, and the setting that turns off the other
  person's must-haves;
- the ranking order, and that hidden profiles disappear without a rebuild;
- that changing preferences rebuilds the list;
- the "new profiles only" view;
- daily matches staying the same all day, avoiding repeats and filling
  gaps with repeats;
- the score explanation;
- 404 for hidden profiles and the member's own;
- feedback;
- choosing must-haves, including refusing unknown ones;
- that only members can use these endpoints;
- that matches still work when Redis is down;
- that an unknown default must-have stops the API from starting.

On a Realme RMX3867 (Android 16), against the local API, with six synthetic
profiles and a test member (Kochi; looking for a Christian woman aged 25 to
30 in Kerala, vegetarian, with nursing or an MBA):

- The scheduled job prepared daily matches for all 7 members with no errors.
- Best matches listed 4 profiles: 93%, 90%, 89% and 62%. These agree with the
  scores worked out by hand. A Hindu profile, and a profile whose own
  must-have the member did not meet, were left out.
- The profile detail showed every factor with its reason and the note.
- "Not interested" removed the profile; going back showed 3 matches.
- Today showed the same 3.
- Making age a must-have and saving removed the 31-year-old at once.
- The partner preferences screen showed the new fields with their saved
  values.

The test accounts, their data and their cache keys were deleted afterwards.

## Not verified

- **Docker Compose, CI and a real scheduler:** Docker is not installed on the
  development machine. The daily job was run by hand; production needs cron
  or a similar scheduler to run it.
- **Speed with many members:** a rebuild scores up to 1,000 candidates
  (`MATCH_CANDIDATE_POOL`) in Python. This is fine at launch size; a large
  member base will need the work moved to a background queue.

## Known limitations

- Blocking is Sprint 6. Blocked members will be excluded through
  `discoverable_condition`, which matchmaking already uses on every read.
- Feedback is stored but does not change the ranking yet. `Ranker` in
  `app/modules/matchmaking/scoring.py` is where a learned model can replace
  the rules.
- Candidates are taken most recently active first. A very large pool beyond
  `MATCH_CANDIDATE_POOL` is not scored.
- Text preferences (religions, places, qualification and occupation words)
  match what members typed, ignoring case. Fixed lists of values come with
  the admin panel in Sprint 11.
