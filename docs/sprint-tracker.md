# Sprint tracker

Sprint numbers follow the SRS (*Matrimonial Platform: Software Requirements and
Sprint Execution Plan*, v1.0, 20 December 2026). The first scaffolding pass was
recorded as "Sprint 0"; it is part of SRS Sprint 1.

A sprint moves to **Approved** only after the owner has reviewed it. The next
sprint does not start before that.

| Sprint | Name | Status | Record |
|--------|------|--------|--------|
| 1 | Foundation | Approved | [sprint-01](sprints/sprint-01-foundation.md), [sprint-00](sprints/sprint-00-foundation.md) |
| 2 | Authentication | Approved | [sprint-02](sprints/sprint-02-authentication.md) |
| 3 | Profiles | Approved | [sprint-03](sprints/sprint-03-profiles.md) |
| 4 | Discovery | Approved | [sprint-04](sprints/sprint-04-discovery.md) |
| 5 | Matching | Approved | [sprint-05](sprints/sprint-05-matchmaking.md) |
| 6 | Connections | Approved | [sprint-06](sprints/sprint-06-connections.md) |
| 7 | Chat | Approved | [sprint-07](sprints/sprint-07-chat.md) |
| 8 | Safety | Approved | [sprint-08](sprints/sprint-08-safety.md) |
| 9 | Payments | Approved | [sprint-09](sprints/sprint-09-payments.md) |
| 10 | Dashboard | Approved | [sprint-10](sprints/sprint-10-notifications.md) |
| 11 | Admin | Approved | [sprint-11](sprints/sprint-11-admin.md) |
| 12 | Release | Not started | |

## Client decisions needed

| Decision | Needed before |
|----------|---------------|
| Final Terms of Use and Privacy Policy text and version | Release |
| SMS provider, SMTP account and Google OAuth client (development mocks until then) | Testing with real users |
| Sprint 4 defaults: other gender only; "Near me" by state; any member may search before approval; income filter only for incomes shown to everyone (see [sprint-04](sprints/sprint-04-discovery.md#defaults-to-confirm)) | To be discussed with the client; the defaults stay until then |
| Sprint 5 defaults: factor weights; default must-haves (marital status, religion); the other person's must-haves respected; 10 daily matches (see [sprint-05](sprints/sprint-05-matchmaking.md#defaults-to-confirm)) | To be discussed with the client; the defaults stay until then |
| Sprint 6 defaults: 10 interests a day; 30 days before resending after a decline; blocks work both ways and end the connection; connections see contact details (see [sprint-06](sprints/sprint-06-connections.md#defaults-to-confirm)) | To be discussed with the client; the defaults stay until then |
| Sprint 7 defaults: only connections chat; a block closes the chat and its files; online status shown unless turned off; photos and PDFs up to 10 MB; 30 messages a minute (see [sprint-07](sprints/sprint-07-chat.md#defaults-to-confirm)) | To be discussed with the client; the defaults stay until then |
| Virus scanner for chat attachments (attachments stay `disabled` outside development until then) | Release |
| Sprint 8 defaults: identity verification optional (no Aadhaar); documents deleted 30 days after the decision; closed accounts erased after 30 days; 3 reporters flag a member; support staff may read a reported conversation's last 50 messages (see [sprint-08](sprints/sprint-08-safety.md#defaults-to-confirm)) | To be discussed with the client; the defaults stay until then |
| Identity verification provider and legal review of document handling | Release |
| Sprint 9 defaults: free tier keeps chat and contact access with 10 interests a day; advanced filters (income, diet, smoking, drinking) are paid; after expiry members read old chats and send only if their tier has chat; renewal of the same plan continues after the current period; refunds by finance staff, a full refund ends the plan; 18% tax included in prices (see [sprint-09](sprints/sprint-09-payments.md#defaults-to-confirm)) | To be discussed with the client; the defaults stay until then |
| Plans and prices; Razorpay account (keys and webhook secret); whether Android purchases must use Google Play Billing; GST details for invoices | Before taking real payments |
| Sprint 10 defaults: in-app and push on for every kind, email on for verification, payment and membership ending; profile views told anonymously once a day; messages in one chat make one notice until read; expiry reminder 3 days before; dashboard views over 30 days (see [sprint-10](sprints/sprint-10-notifications.md#defaults-to-confirm)) | To be discussed with the client; the defaults stay until then |
| Firebase project for push notifications (FCM service account and the app's Firebase setup) | Before pushes reach phones |
| Sprint 11 defaults: support staff manage banners, pages and campaigns, only super admins manage master lists, settings and staff; exports leave out names and contact details; 50 000 rows per export; "active" means the last 30 days; starter master lists are placeholders; banners are text only (see [sprint-11](sprints/sprint-11-admin.md#defaults-to-confirm)) | To be discussed with the client; the defaults stay until then |
| The client's master lists, page text (Terms of use, Privacy policy, About us, FAQs) and support email and phone | Release |

## Client decisions made

| Date | Decision |
|------|----------|
| 22 December 2026 | Minimum age is 21 for men and 18 for women |
| 22 December 2026 | A family member may create the profile |
| 22 December 2026 | A deleted account cannot be restored by signing in |
| 22 December 2026 | Gender is male or female for now; more options may follow |
| 22 December 2026 | Sprint 3 approved with its defaults as built: profiles need staff approval; editing an approved profile sends it back for review; photos are visible to all members unless the member chooses connections only |
| 22 December 2026 | Brand: the product is named "Nissi Matrimony" and uses the client's logo and its colours (plum and gold) in the app and admin panel |
| 22 December 2026 | Sprint 4 approved; its defaults stay as built until they are discussed with the client |
| 22 December 2026 | Sprint 5 approved; its defaults stay as built until they are discussed with the client |
| 22 December 2026 | Sprint 6 approved; its defaults stay as built until they are discussed with the client |
| 22 December 2026 | Sprint 7 approved; its defaults stay as built until they are discussed with the client |
| 22 December 2026 | Sprint 8 approved; its defaults stay as built until they are discussed with the client |
| 22 December 2026 | Sprint 9 approved; its defaults stay as built until they are discussed with the client |
| 22 December 2026 | Sprint 10 approved; its defaults stay as built until they are discussed with the client |
| 22 December 2026 | Sprint 11 approved; its defaults stay as built until they are discussed with the client |
