# Sprint 2 — Authentication and Accounts

**Status:** Built, awaiting approval
**Scope:** SRS Sprint 2. Endpoints are listed in [api.md](../api.md).

## Added

| Area | What was added |
|------|----------------|
| Registration | Mobile number or email, confirmed with a 6-digit code. The account is created only after the code is verified |
| Sign-in | One-time code, password, or Google |
| Password reset | By code; signs the account out on every device |
| Sessions | 15-minute JWT access token, rotating single-use refresh token, sign out on one or all devices |
| Eligibility | Minimum age, accepted terms version, and who created the profile (self or family) |
| Account status | Active, suspended or deleted. Deletion is final |
| Roles | Five seeded roles; `CurrentUser` and `require_roles(...)` guards |
| Mobile | Splash, welcome, registration, code, sign-in and password reset screens; Profile tab with sign out and delete account |
| Admin panel | Staff sign-in, session restore and sign out. The Sprint 1 development bypass is removed |
| Database | Migrations `0002_auth_and_users` and `0003_release_deleted_identifiers` |

## Security decisions

- Passwords use Argon2. One-time codes and refresh tokens are stored only as hashes.
- Codes expire after 5 minutes and allow 5 attempts. Resends have a 30-second
  cooldown, and sends are limited per identifier and per IP address.
- Registration, sign-in and reset give the same answer whether or not an
  account exists.
- Reusing an old refresh token revokes the session. A 10-second grace period
  covers a lost response.
- Every authenticated request checks the session and the account in the
  database, so revocation takes effect immediately.
- The mobile refresh token is kept in the Android Keystore. The admin refresh
  token is an `HttpOnly`, `SameSite=Strict` cookie.
- Staff accounts are created only from the command line
  (`python -m app.modules.auth.create_staff EMAIL ROLE`); no endpoint grants a role.
- Staging and production refuse to start with the console message providers or
  the example JWT secret.

All limits are environment settings; see `backend/.env.example`.

## Confirmed by the client (22 December 2026)

- Minimum age is 21 for men and 18 for women.
- A family member may create the profile. The form asks them to confirm the
  person's consent.
- Gender is male or female for now; more options may be added later.
- A deleted account cannot be restored.

The same email or mobile number can register a new account after deletion. It
has no link to the old one. This is a design choice, not a client decision.

## Verification (22 December 2026)

Run on Windows without Docker, against Postgres 16.15 and Redis 7.4.11.

| Check | Result |
|-------|--------|
| Backend `ruff check .` | Clean |
| Backend `pytest` | 61 passed |
| Mobile `tsc --noEmit`, `eslint` | Clean |
| Mobile `jest` | 16 passed |
| Admin `oxlint`, `tsc` and `vite build` | Clean |
| Admin `vitest` | 4 passed |
| Android debug build (arm64) | Built and installed |

Checked by hand on an Android 16 phone with an email account: registration,
code verification, session kept after an app restart, sign out, wrong password
rejected, password sign-in, password reset, one-time code sign-in and deletion
request.

## Not verified

- **Google sign-in:** needs a Google OAuth client. The button stays hidden until
  `GOOGLE_WEB_CLIENT_ID` is set.
- **SMTP email:** the adapter has not sent a real message.
- **Mobile number registration on a phone:** covered by the backend tests only.
- **Admin panel in a browser:** covered by component tests and direct API calls.
- **Docker Compose and CI:** Docker is not installed on the development machine,
  and the branch has not been pushed.

## Known limitations

- No SMS provider has been chosen. Codes for mobile numbers work only through
  the development console; production must use `SMS_PROVIDER=disabled` until a
  provider is added.
- The Terms of Use and Privacy Policy have no text yet; the recorded version is
  `draft-1`.
- A user cannot yet add a second contact (for example an email to a
  mobile-number account).
- Deleting an account closes it at once, but its data stays in the database until
  erasure and retention rules are built in Sprint 8.
- Behind a reverse proxy, the server must be configured to trust its forwarded
  headers, or IP limits will apply to the proxy instead of each client.
