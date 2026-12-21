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
| DELETE | `/users/me` | Delete the account; it cannot be restored |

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
