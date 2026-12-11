# Errors, pagination and export

Every endpoint uses the same envelope, the same paging parameters and the same limits, so the
frontend has one place to handle failures.

## Error envelope

```json
{
  "error": {
    "code": "not_found",
    "message": "La licitación no existe",
    "details": null
  }
}
```

| Field | Meaning |
| --- | --- |
| `code` | Stable machine-readable identifier; the client branches on this, never on the message |
| `message` | Human-readable text in the UI language |
| `details` | Optional structured context (field errors, limit reached, provider message) |

Codes are stable strings such as `not_found`, `unauthorized`, `forbidden`, `validation_error`,
`conflict`, `rate_limited`, `service_unavailable` and `internal_error`. A validation failure carries
the field-level details so the form can point at the offending input.

Errors are produced by one exception handler, so an unexpected exception also comes back in the
same shape and never leaks a stack trace to the client. The correlation id of the request is written
to the log line, which is how a reported failure is traced to its log entry.

### Status mapping

| Status | When |
| --- | --- |
| 400 | Malformed request or an invalid filter combination |
| 401 | Missing, expired or invalid credentials |
| 403 | Authenticated but the role is not allowed, or the resource belongs to someone else |
| 404 | Unknown tender code, document, user or session |
| 409 | Conflicting state (analysis already running, sync already in progress) |
| 422 | Validation error with field details |
| 429 | A quota or rate limit was reached |
| 503 | A dependency (database, storage, AI provider) is unavailable |

## Pagination

List endpoints take `page` (1-based, default 1) and `pageSize` (default 20, maximum 100). Responses
carry the page items plus the total count and the page metadata, so the table can render the
pager without a second request.

Paging is stable because the ordering always ends with a unique key: two rows with the same close
date cannot swap between pages.

## Timeouts and long operations

- Search requests are bounded; a filter set that would exceed the budget is rejected instead of
  holding a connection.
- Synchronizations, analyses and document indexing are queued, not performed inside the request.
  The client polls a progress endpoint and the UI shows the state.
- CSV export streams rows with a bounded number of concurrent exports, so a large export cannot
  exhaust the connection pool.

## Rate limits and quotas

| Limit | Scope |
| --- | --- |
| Analysis quota per calendar day | Per account, configurable |
| Vigilance screenings per day | Per deployment, `VIGILANCIA_MAX_SCREENINGS_DIA` |
| Concurrent exports | Per deployment, tracked in Redis |
| Login attempts | Per account and per IP, with a lockout window |

Exceeding any of them returns `429` with a `details` object that states which limit was reached
and when it resets.

## Downloads

`GET /api/v1/licitaciones/{codigo}/documentos/{documento_id}/archivo` streams the file through the
API, with the authorization check performed before the storage read. Files are served with their
recorded content type and a filename hint, never with an inline HTML content type, so a malicious
document cannot execute in the browser's context.

## Related sections

- [Endpoint reference](endpoints.md) for the operations these conventions apply to.
- [Quality: security testing](../08-quality/security-testing.md) for the tests that pin these
  behaviours.
