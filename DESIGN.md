# DESIGN.md — approval-service

## Data model

### `approval_requests`

Central table. One row per approval request.

| Column | Type | Notes |
|---|---|---|
| `id` | UUID (string) | PK, generated |
| `workspace_id` | string | Tenant scope; all queries filter by this |
| `source_type` | enum | `publication \| scenario \| edit \| external` |
| `source_id` | string | External ID of the content being approved |
| `title` | string | Human-readable label |
| `description` | text | Optional detail |
| `status` | enum | `pending \| approved \| rejected \| cancelled` |
| `idempotency_key` | string, nullable, unique | Client-supplied dedup key |
| `created_by` | string | User ID from auth header |
| `created_at` / `updated_at` | timestamptz | Timestamps |

### `approval_reviewers`

M:N list of reviewers per request. External user IDs only.

### `audit_entries`

Immutable log of every state change.

| Column | Notes |
|---|---|
| `actor_id` | Who made the change |
| `action` | `created \| approved \| rejected \| cancelled` |
| `comment` | Approve comment or reject/cancel reason |
| `created_at` | When it happened |

This is the audit trail required by the spec ("каждое успешное изменение должно оставлять след").

---

## Service boundaries

External entities (publications, scenarios, users, workspaces) are referenced by opaque string IDs only.  
No foreign-key joins to other services. No HTTP calls to external services during request handling.

---

## Duplicate / idempotency handling

Two mechanisms, applied in order on `POST /approval-requests`:

1. **Client idempotency key** (`idempotency_key` field): if the same key is seen twice, the original record is returned (HTTP 201) without creating a duplicate.
2. **Business constraint**: only one `pending` request is allowed per `(workspace_id, source_type, source_id)`. A second attempt while one is still pending returns HTTP 409.

Once a request reaches a final state (`approved`, `rejected`, `cancelled`) a new request for the same source can be created.

---

## Final-state enforcement

`FINAL_STATUSES = {approved, rejected, cancelled}`

Any decide or cancel action on a request already in a final state returns HTTP 409. Transitions are enforced in the service layer, not just at the DB level, so the error message is always human-readable.

---

## Events / integration readiness

`app/services/events.py` contains an `emit_event(event_type, payload)` stub.  
Currently it logs to stdout. In production it would publish to a message broker (Kafka, RabbitMQ, SNS, etc.) with no code changes outside `emit_event`.

Events emitted:

| Event | When |
|---|---|
| `approval_request.created` | After successful creation |
| `approval_request.approved` | After approve |
| `approval_request.rejected` | After reject |
| `approval_request.cancelled` | After cancel |

Payloads contain only `request_id` and `workspace_id`—no secrets, tokens, emails, storage keys, or provider data.

---

## Security / data hygiene

- Response schemas (`*Out` classes in `schemas/approval.py`) are explicit allow-lists. No ORM model is returned directly.
- `idempotency_key` is stored internally but never returned in responses.
- Auth headers (`X-User-Id`, `X-Permissions`) are never echoed in responses or logs.

---

## Known trade-offs

| Decision | Rationale |
|---|---|
| SQLite by default | Zero-dependency local start. One env-var swap to PostgreSQL. |
| Header auth stub | The spec explicitly allows a stub for local dev. |
| No per-reviewer decision tracking | Spec doesn't require it; single final decision per request is sufficient. |
| Unique constraint `(workspace_id, source_type, source_id)` allows re-creation after final state | Enables re-approval workflows without data cleanup. |
| No soft-delete | Cancelled requests remain queryable; status filter is enough. |
