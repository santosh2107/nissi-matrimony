# Sprint tracker

Sprint numbers follow the SRS (*Matrimonial Platform: Software Requirements and
Sprint Execution Plan*, v1.0, 20 December 2026). The first scaffolding pass was
recorded as "Sprint 0"; it is part of SRS Sprint 1.

A sprint moves to **Approved** only after the owner has reviewed it. The next
sprint does not start before that.

| Sprint | Name | Status | Record |
|--------|------|--------|--------|
| 1 | Foundation | Approved | [sprint-01](sprints/sprint-01-foundation.md), [sprint-00](sprints/sprint-00-foundation.md) |
| 2 | Authentication | Built, awaiting approval | [sprint-02](sprints/sprint-02-authentication.md) |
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
| Final Terms of Use and Privacy Policy text and version | Release |
| SMS provider, SMTP account and Google OAuth client (development mocks until then) | Testing with real users |
| Profile approval: mandatory or automatic; photo and contact visibility | Sprint 3 |
| Free interest limit; blocking behaviour | Sprint 6 |
| Chat eligibility; what happens to chats when a membership expires | Sprint 7 |
| Identity verification policy and document retention | Sprint 8 |
| Plans, prices, renewal, refunds; payment provider and store billing rules | Sprint 9 |

## Client decisions made

| Date | Decision |
|------|----------|
| 22 December 2026 | Minimum age is 21 for men and 18 for women |
| 22 December 2026 | A family member may create the profile |
| 22 December 2026 | A deleted account cannot be restored by signing in |
| 22 December 2026 | Gender is male or female for now; more options may follow |
