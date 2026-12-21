# Sprint tracker

Sprint numbers follow the SRS (*Matrimonial Platform: Software Requirements and
Sprint Execution Plan*, v1.0, 20 December 2026). The first scaffolding pass was
recorded as "Sprint 0"; it is part of SRS Sprint 1.

A sprint moves to **Approved** only after the owner has reviewed it. The next
sprint does not start before that.

| Sprint | Name | Status | Record |
|--------|------|--------|--------|
| 1 | Foundation | Built, awaiting approval | [sprint-01](sprints/sprint-01-foundation.md), [sprint-00](sprints/sprint-00-foundation.md) |
| 2 | Authentication | Not started | |
| 3 | Profiles | Not started | |
| 4 | Discovery | Not started | |
| 5 | Matching | Not started | |
| 6 | Connections | Not started | |
| 7 | Chat | Not started | |
| 8 | Safety | Not started | |
| 9 | Payments | Not started | |
| 10 | Dashboard | Not started | |
| 11 | Admin | Not started | |
| 12 | Release | Not started | |

## Client decisions needed

| Decision | Needed before |
|----------|---------------|
| Minimum age; consent; whether family members may create a profile | Sprint 2 |
| OTP, email and Google OAuth provider accounts (development mocks until then) | Sprint 2 sign-off with real providers |
| Profile approval: mandatory or automatic; photo and contact visibility | Sprint 3 |
| Free interest limit; blocking behaviour | Sprint 6 |
| Chat eligibility; what happens to chats when a membership expires | Sprint 7 |
| Identity verification policy and document retention | Sprint 8 |
| Plans, prices, renewal, refunds; payment provider and store billing rules | Sprint 9 |
