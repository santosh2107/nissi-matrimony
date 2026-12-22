# Sprint 9 — Subscriptions and payments

**Status:** Approved (22 December 2026). The defaults below stay as built until
they are discussed with the client.
**Scope:** SRS Sprint 9. Endpoints are in [api.md](../api.md#plans-and-payments).
No payment account exists yet, so purchases run against a development mock
provider that takes no money and that staging and production refuse. The
Razorpay adapter is built and tested against recorded responses, not against a
live account.

## Added

| Area | What was added |
|------|----------------|
| Plans | Finance staff create paid plans (code, name, description, features) and price them for the durations in `PLAN_DURATIONS` (1, 3 and 12 months). A new price replaces the current one for that duration; the old one stays on record, so earlier orders keep what they were charged. New plans start switched off |
| Features | `advanced_search`, `visibility_boost`, `chat`, `contact_access`, and `interests_per_day` (0 = no limit). The free tier is configuration: `FREE_PLAN_FEATURES` (default chat and contact access) and `INTEREST_DAILY_LIMIT` (10). A paid plan adds to the free tier and never takes anything away |
| Entitlements | One service, `billing/entitlements.py`, decides what a member may do: the free tier plus every valid paid membership. Entitlements are separate from roles. A membership is valid from its start to its end date; nothing has to run for it to expire |
| Enforcement | On the server: the daily interest limit comes from the plan; filters in `ADVANCED_SEARCH_FILTERS` (income, diet, smoking, drinking) need `advanced_search` in search and saved searches; members with `visibility_boost` come first in the newest-first search; starting a chat and sending need `chat`; contact details need `contact_access`. Privacy and consent are checked first, so a plan never shows what another member has not shared or allows chat without a connection |
| Buying | The app sends only the plan price's id and an optional coupon; the server sets the amount. The server opens an order with the provider, the app pays on the provider's page, then sends the result. The server checks the signature with its secret and asks the provider for the payment's status, order and amount; only a captured payment of the right amount activates the plan. The order row is locked, so the app's report and the webhook cannot both record it; repeats return the same membership |
| Webhooks | `POST /webhooks/razorpay` (and `mock` locally) accept events only with a valid signature over the exact body. Each event id is stored once (`payment_webhooks`); a repeat changes nothing. Only ids and the outcome are stored, never the payload, which carries the payer's contact details |
| Renewal | Buying the same plan again starts when the current period ends; a different plan starts at once and the member has the features of both |
| Invoices | Each payment gets a numbered invoice (`NM-INV-2026-000001`). Prices include `INVOICE_TAX_PERCENT` (18%); the invoice shows the taxable value and tax |
| Refunds | Finance staff refund part or all of a payment through the provider, with a reason, never more than is left. A full refund ends the membership; a partial one can too. Staff can also end a membership without a refund. Both are in the audit log |
| Coupons | Percent or amount off, optionally for one plan, with a use limit and end date. A member can use a coupon once; it cannot bring the price below `PAYMENT_MIN_AMOUNT_PAISE` |
| Financial history | Payments and invoices cannot be changed or deleted (database trigger). Erasing an account clears only their link to the member; the record stays |
| Abuse limits | `PAYMENT_ORDERS_PER_HOUR` (10) orders per member. Orders expire for checkout after `PAYMENT_ORDER_TTL_MINUTES` (30); a payment the provider confirms is still honoured |
| Providers | `PAYMENT_PROVIDER`: `mock` (development only; refused in staging and production), `razorpay` (needs `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`; the app refuses to start without them), or `disabled` |
| Mobile | Profile › Premium plans: current membership and what it includes, plans with their prices, checkout with coupon, the server's price, and success, pending ("Check again") and failure ("Try again") states. Profile › Payment history: payments, refunds and invoices. With the mock provider the checkout shows a clearly marked test payment |
| Admin | Plans (create, features, prices, on sale), Payments (period totals, refunds, end a membership), Coupons. Shown to finance staff and super admins only |
| Database | Migration `0010`: `subscription_plans`, `plan_features`, `plan_prices`, `coupons`, `payment_orders`, `payments`, `user_subscriptions`, `invoices`, `refunds`, `payment_webhooks`, the invoice number sequence, and the trigger that protects payments and invoices |

## Permissions

| Role | Can |
|------|-----|
| Finance staff | Plans, prices, coupons, payment reports, refunds, ending memberships |
| Super admin | All of the above, and the audit log of these changes |
| Member | Buy, see their membership, payments and invoices |

## Defaults to confirm

Each number or list is a setting.

- The free tier keeps chat and contact access and 10 interests a day, so
  nothing members could do before Sprint 9 is taken away. The client may make
  chat or contact access paid by changing `FREE_PLAN_FEATURES`.
- Paid "advanced" filters: income, diet, smoking and drinking.
- **When a membership expires:** members can still read their old messages;
  sending needs the `chat` feature, which the free tier has by default.
- Renewing the same plan continues after the current period; there is no
  automatic renewal (each purchase is a one-time payment).
- Refunds only by finance staff, with a reason; a full refund ends the plan.
- Prices include 18% tax.

## Still needed before real payments

- A Razorpay account: key id, key secret and webhook secret.
- Whether Android purchases must go through Google Play Billing. Google Play
  generally requires its own billing for digital subscriptions sold in an
  app; this decides whether the app uses Razorpay checkout, Play Billing, or
  both. The provider interface is ready for a second provider; neither the
  Razorpay checkout SDK nor Play Billing is in the app yet. Until then, the app
  shows that online payment is not available when the server uses Razorpay.
- Business name, address and GSTIN to print on invoices.

## Verification (22 December 2026)

Run on Windows without Docker, against Postgres 16.15 and Redis 7.4.11.

| Check | Result |
|-------|--------|
| Backend `ruff check .` | All checks passed |
| Backend `pytest` | 233 passed (21 new in `test_billing.py`) |
| Migration `0010` | upgrade, downgrade, upgrade, `alembic check`: no differences |
| Mobile `tsc --noEmit` | 0 errors |
| Mobile `eslint` | 0 errors |
| Mobile `jest` | 48 passed, 13 suites (5 new in `premiumFlow.test.tsx`) |
| Admin `lint` | 0 problems |
| Admin `vitest` | 21 passed (5 new in `Billing.test.tsx`) |
| Admin `build` | Succeeded |

Live run against the development server: staff created a plan, three prices
and a coupon; the member was refused an advanced filter (`PLAN_REQUIRED`) and
a client-supplied price (422); bought with the coupon (₹1,299.00 − ₹129.90 =
₹1,169.10); a forged signature, a forged webhook and a declined payment
unlocked nothing; the repeated verify and repeated webhook changed nothing
(`duplicate`); the plan unlocked the filter; a partial refund kept the
membership; the database refused to change a payment; the audit log held the
plan, coupon and refund entries. On the phone (Realme, Android): the Premium
screen showed the membership and plans, a 1-month purchase with the test
provider showed "Payment received" and started after the current period, and
payment history showed the refund and the invoice with its tax split. The
synthetic data was removed afterwards.
