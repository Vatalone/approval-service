# approval-service

Backend service for content approval workflows.

## Stack

- Python 3.12 + FastAPI
- SQLAlchemy 2 + Alembic
- SQLite (local) / PostgreSQL (Docker Compose)

---

## Quick start (SQLite, no Docker)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Apply migrations
alembic upgrade head

# 3. Run the server
uvicorn app.main:app --reload
# → http://localhost:8000
# → http://localhost:8000/docs   (Swagger UI)
```

## Quick start (Docker Compose + PostgreSQL)

```bash
docker compose up --build
# → http://localhost:8000
```

Migrations run automatically on container start.

---

## Running tests

```bash
pytest -v
```

All tests use an in-memory SQLite database and require no external services.

---

## Auth

The service uses a **header-based auth stub** suitable for local development.  
Every request must carry three headers:

| Header | Description |
|---|---|
| `X-User-Id` | ID of the acting user |
| `X-Workspace-Id` | Workspace the user is operating in |
| `X-Permissions` | Comma-separated list of granted permissions |

Available permissions:

| Permission | Required for |
|---|---|
| `approval:read` | GET requests |
| `approval:create` | POST (create) |
| `approval:decide` | approve / reject |
| `approval:cancel` | cancel |

### Example

```bash
curl -X POST http://localhost:8000/api/v1/workspaces/ws_1/approval-requests \
  -H "Content-Type: application/json" \
  -H "X-User-Id: usr_1" \
  -H "X-Workspace-Id: ws_1" \
  -H "X-Permissions: approval:read,approval:create,approval:decide,approval:cancel" \
  -d '{
    "source_type": "publication",
    "source_id": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewer_user_ids": ["usr_1", "usr_2"]
  }'
```

---

## API

```
GET  /health
GET  /ready

POST /api/v1/workspaces/{workspace_id}/approval-requests
GET  /api/v1/workspaces/{workspace_id}/approval-requests
GET  /api/v1/workspaces/{workspace_id}/approval-requests/{request_id}

POST /api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/approve
POST /api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/reject
POST /api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/cancel
```

Decision payloads:

```json
// approve
{ "comment": "Approved" }

// reject
{ "reason": "Brand tone is wrong" }

// cancel
{ "reason": "Draft was removed" }
```

---

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./approval.db` | SQLAlchemy database URL |
