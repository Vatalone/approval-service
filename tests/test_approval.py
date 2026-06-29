import pytest
from tests.conftest import HEADERS, WS, USER, create_request


# ──────────────────────────────────────────────────────────
# Health
# ──────────────────────────────────────────────────────────

def test_health(client):
    assert client.get("/health").status_code == 200


def test_ready(client):
    assert client.get("/ready").status_code == 200


# ──────────────────────────────────────────────────────────
# Auth stub
# ──────────────────────────────────────────────────────────

def test_missing_auth_headers_returns_401(client):
    resp = client.get(f"/api/v1/workspaces/{WS}/approval-requests")
    assert resp.status_code == 401


def test_missing_permission_returns_403(client):
    headers = {**HEADERS, "X-Permissions": "approval:read"}
    resp = client.post(
        f"/api/v1/workspaces/{WS}/approval-requests",
        json={"source_type": "publication", "source_id": "pub_1", "title": "x"},
        headers=headers,
    )
    assert resp.status_code == 403


# ──────────────────────────────────────────────────────────
# Workspace isolation
# ──────────────────────────────────────────────────────────

def test_workspace_isolation(client):
    """User of ws_1 cannot access ws_2."""
    resp = client.get(
        "/api/v1/workspaces/ws_2/approval-requests",
        headers=HEADERS,  # X-Workspace-Id = ws_1
    )
    assert resp.status_code == 403


# ──────────────────────────────────────────────────────────
# Create
# ──────────────────────────────────────────────────────────

def test_create_approval_request(client):
    resp = create_request(client)
    assert resp.status_code == 201
    data = resp.json()
    assert data["source_id"] == "pub_123"
    assert data["status"] == "pending"
    assert data["created_by"] == USER
    # audit trail
    assert len(data["audit_entries"]) == 1
    assert data["audit_entries"][0]["action"] == "created"


def test_no_secret_fields_in_response(client):
    """Response must not contain tokens, emails, storage keys, etc."""
    resp = create_request(client)
    raw = resp.text.lower()
    for bad in ("password", "token", "secret", "signed_url", "provider_payload"):
        assert bad not in raw


def test_create_duplicate_idempotency_key_returns_same_record(client):
    r1 = create_request(client, idempotency_key="idem-1")
    r2 = create_request(client, idempotency_key="idem-1")
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["id"] == r2.json()["id"]


def test_create_duplicate_source_returns_409(client):
    create_request(client)
    resp = create_request(client)
    assert resp.status_code == 409


# ──────────────────────────────────────────────────────────
# List & Get
# ──────────────────────────────────────────────────────────

def test_list_requests(client):
    create_request(client)
    resp = client.get(f"/api/v1/workspaces/{WS}/approval-requests", headers=HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert len(body["items"]) == 1


def test_get_request(client):
    req_id = create_request(client).json()["id"]
    resp = client.get(f"/api/v1/workspaces/{WS}/approval-requests/{req_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["id"] == req_id


def test_get_nonexistent_returns_404(client):
    resp = client.get(f"/api/v1/workspaces/{WS}/approval-requests/no-such-id", headers=HEADERS)
    assert resp.status_code == 404


# ──────────────────────────────────────────────────────────
# Approve
# ──────────────────────────────────────────────────────────

def test_approve_request(client):
    req_id = create_request(client).json()["id"]
    resp = client.post(
        f"/api/v1/workspaces/{WS}/approval-requests/{req_id}/approve",
        json={"comment": "Looks good"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "approved"
    actions = [e["action"] for e in data["audit_entries"]]
    assert "approved" in actions


def test_approve_already_approved_returns_409(client):
    req_id = create_request(client).json()["id"]
    client.post(
        f"/api/v1/workspaces/{WS}/approval-requests/{req_id}/approve",
        json={},
        headers=HEADERS,
    )
    resp = client.post(
        f"/api/v1/workspaces/{WS}/approval-requests/{req_id}/approve",
        json={},
        headers=HEADERS,
    )
    assert resp.status_code == 409


# ──────────────────────────────────────────────────────────
# Reject
# ──────────────────────────────────────────────────────────

def test_reject_request(client):
    req_id = create_request(client).json()["id"]
    resp = client.post(
        f"/api/v1/workspaces/{WS}/approval-requests/{req_id}/reject",
        json={"reason": "Brand tone is wrong"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


def test_cannot_approve_after_reject(client):
    req_id = create_request(client).json()["id"]
    client.post(
        f"/api/v1/workspaces/{WS}/approval-requests/{req_id}/reject",
        json={"reason": "x"},
        headers=HEADERS,
    )
    resp = client.post(
        f"/api/v1/workspaces/{WS}/approval-requests/{req_id}/approve",
        json={},
        headers=HEADERS,
    )
    assert resp.status_code == 409


# ──────────────────────────────────────────────────────────
# Cancel
# ──────────────────────────────────────────────────────────

def test_cancel_request(client):
    req_id = create_request(client).json()["id"]
    resp = client.post(
        f"/api/v1/workspaces/{WS}/approval-requests/{req_id}/cancel",
        json={"reason": "Draft was removed"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"


def test_cannot_cancel_approved(client):
    req_id = create_request(client).json()["id"]
    client.post(
        f"/api/v1/workspaces/{WS}/approval-requests/{req_id}/approve",
        json={},
        headers=HEADERS,
    )
    resp = client.post(
        f"/api/v1/workspaces/{WS}/approval-requests/{req_id}/cancel",
        json={"reason": "too late"},
        headers=HEADERS,
    )
    assert resp.status_code == 409


# ──────────────────────────────────────────────────────────
# Status filter
# ──────────────────────────────────────────────────────────

def test_list_filter_by_status(client):
    req_id = create_request(client).json()["id"]
    client.post(
        f"/api/v1/workspaces/{WS}/approval-requests/{req_id}/approve",
        json={},
        headers=HEADERS,
    )
    # Create a second pending request with different source
    create_request(client, source_id="pub_456")

    pending = client.get(
        f"/api/v1/workspaces/{WS}/approval-requests?status=pending",
        headers=HEADERS,
    ).json()
    assert pending["total"] == 1

    approved = client.get(
        f"/api/v1/workspaces/{WS}/approval-requests?status=approved",
        headers=HEADERS,
    ).json()
    assert approved["total"] == 1
