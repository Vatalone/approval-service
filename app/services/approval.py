"""
Approval service business logic.

Constraints enforced here:
  1. Workspace isolation – every query is scoped by workspace_id.
  2. Idempotency   – duplicate creation requests return the existing record.
  3. Final states  – approved / rejected / cancelled requests cannot be re-decided.
  4. Audit trail   – every state change is recorded in audit_entries.
  5. Events        – domain events are emitted (stub) after each state change.
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.approval import (
    ApprovalRequest, ApprovalReviewer, AuditEntry,
    RequestStatus,
)
from app.schemas.approval import (
    ApprovalRequestCreate, ApprovePayload, RejectPayload, CancelPayload,
)
from app.services.events import emit_event


FINAL_STATUSES = {RequestStatus.approved, RequestStatus.rejected, RequestStatus.cancelled}


# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────

def _get_request_or_404(
    db: Session, workspace_id: str, request_id: str
) -> ApprovalRequest:
    req = (
        db.query(ApprovalRequest)
        .filter_by(id=request_id, workspace_id=workspace_id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found")
    return req


def _add_audit(
    db: Session,
    request: ApprovalRequest,
    actor_id: str,
    action: str,
    comment: Optional[str] = None,
) -> AuditEntry:
    entry = AuditEntry(
        request_id=request.id,
        actor_id=actor_id,
        action=action,
        comment=comment,
    )
    db.add(entry)
    return entry


# ──────────────────────────────────────────────────────────────────────────────
# CRUD
# ──────────────────────────────────────────────────────────────────────────────

def create_approval_request(
    db: Session,
    workspace_id: str,
    actor_id: str,
    payload: ApprovalRequestCreate,
) -> ApprovalRequest:
    # Idempotency: client-supplied key takes priority
    if payload.idempotency_key:
        existing = (
            db.query(ApprovalRequest)
            .filter_by(workspace_id=workspace_id, idempotency_key=payload.idempotency_key)
            .first()
        )
        if existing:
            return existing

    # Business-level uniqueness: one active (non-final) request per source
    conflict = (
        db.query(ApprovalRequest)
        .filter_by(
            workspace_id=workspace_id,
            source_type=payload.source_type,
            source_id=payload.source_id,
        )
        .filter(ApprovalRequest.status == RequestStatus.pending)
        .first()
    )
    if conflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active approval request already exists for this source",
        )

    req = ApprovalRequest(
        workspace_id=workspace_id,
        source_type=payload.source_type,
        source_id=payload.source_id,
        title=payload.title,
        description=payload.description,
        status=RequestStatus.pending,
        created_by=actor_id,
        idempotency_key=payload.idempotency_key,
    )
    db.add(req)
    db.flush()  # populate req.id before adding children

    for uid in payload.reviewer_user_ids:
        db.add(ApprovalReviewer(request_id=req.id, reviewer_user_id=uid))

    _add_audit(db, req, actor_id, "created")
    db.commit()
    db.refresh(req)

    emit_event("approval_request.created", {"request_id": req.id, "workspace_id": workspace_id})
    return req


def list_approval_requests(
    db: Session,
    workspace_id: str,
    status_filter: Optional[RequestStatus] = None,
    skip: int = 0,
    limit: int = 50,
) -> List[ApprovalRequest]:
    q = db.query(ApprovalRequest).filter_by(workspace_id=workspace_id)
    if status_filter:
        q = q.filter(ApprovalRequest.status == status_filter)
    return q.order_by(ApprovalRequest.created_at.desc()).offset(skip).limit(limit).all()


def count_approval_requests(
    db: Session,
    workspace_id: str,
    status_filter: Optional[RequestStatus] = None,
) -> int:
    q = db.query(ApprovalRequest).filter_by(workspace_id=workspace_id)
    if status_filter:
        q = q.filter(ApprovalRequest.status == status_filter)
    return q.count()


def get_approval_request(
    db: Session,
    workspace_id: str,
    request_id: str,
) -> ApprovalRequest:
    return _get_request_or_404(db, workspace_id, request_id)


# ──────────────────────────────────────────────────────────────────────────────
# Decisions
# ──────────────────────────────────────────────────────────────────────────────

def approve_request(
    db: Session,
    workspace_id: str,
    request_id: str,
    actor_id: str,
    payload: ApprovePayload,
) -> ApprovalRequest:
    req = _get_request_or_404(db, workspace_id, request_id)
    if req.status in FINAL_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Request is already in final state: {req.status}",
        )
    req.status = RequestStatus.approved
    _add_audit(db, req, actor_id, "approved", comment=payload.comment)
    db.commit()
    db.refresh(req)
    emit_event("approval_request.approved", {"request_id": req.id, "workspace_id": workspace_id})
    return req


def reject_request(
    db: Session,
    workspace_id: str,
    request_id: str,
    actor_id: str,
    payload: RejectPayload,
) -> ApprovalRequest:
    req = _get_request_or_404(db, workspace_id, request_id)
    if req.status in FINAL_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Request is already in final state: {req.status}",
        )
    req.status = RequestStatus.rejected
    _add_audit(db, req, actor_id, "rejected", comment=payload.reason)
    db.commit()
    db.refresh(req)
    emit_event("approval_request.rejected", {"request_id": req.id, "workspace_id": workspace_id})
    return req


def cancel_request(
    db: Session,
    workspace_id: str,
    request_id: str,
    actor_id: str,
    payload: CancelPayload,
) -> ApprovalRequest:
    req = _get_request_or_404(db, workspace_id, request_id)
    if req.status in FINAL_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Request is already in final state: {req.status}",
        )
    req.status = RequestStatus.cancelled
    _add_audit(db, req, actor_id, "cancelled", comment=payload.reason)
    db.commit()
    db.refresh(req)
    emit_event("approval_request.cancelled", {"request_id": req.id, "workspace_id": workspace_id})
    return req
