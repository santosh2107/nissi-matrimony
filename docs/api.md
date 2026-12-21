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
| `UNAUTHORIZED` | 401 | Missing or invalid credentials |
| `NOT_FOUND` | 404 | The resource does not exist |
| `SERVICE_UNAVAILABLE` | 503 | A required dependency is down |
| `HTTP_ERROR` | varies | Framework-level error, such as an unknown route |
| `INTERNAL_ERROR` | 500 | Unexpected failure; details are only in the server log |

## Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Liveness. Always 200 while the process runs; reports dependency status |
| GET | `/health/ready` | Readiness. 200 when Postgres and Redis are up, otherwise 503 |

Use `/health/ready` to decide whether to send traffic to an instance, and
`/health` to decide whether to restart it: restarting the API does not repair a
database outage.
