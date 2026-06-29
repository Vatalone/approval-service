from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.auth import AuthContext, get_auth_context
from app.db.session import get_db
from app.models.approval import RequestStatus
from app.schemas.approval import (
    ApprovalRequestCreate,
    ApprovalRequestList,
    ApprovalRequestOut,
    ApprovePayload,
    CancelPayload,
    RejectPayload,
)
from app.services import approval as svc

router = APIRouter()


@router.post(
    "/workspaces/{workspace_id}/approval-requests",
    response_model=ApprovalRequestOut,
    status_code=201,
)
def create_request(
    workspace_id: str,
    payload: ApprovalRequestCreate,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    auth.require("approval:create")
    _check_workspace(auth, workspace_id)
    return svc.create_approval_request(db, workspace_id, auth.user_id, payload)


@router.get(
    "/workspaces/{workspace_id}/approval-requests",
    response_model=ApprovalRequestList,
)
def list_requests(
    workspace_id: str,
    status: Optional[RequestStatus] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    auth.require("approval:read")
    _check_workspace(auth, workspace_id)
    items = svc.list_approval_requests(db, workspace_id, status, skip, limit)
    total = svc.count_approval_requests(db, workspace_id, status)
    return ApprovalRequestList(items=items, total=total)


@router.get(
    "/workspaces/{workspace_id}/approval-requests/{request_id}",
    response_model=ApprovalRequestOut,
)
def get_request(
    workspace_id: str,
    request_id: str,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    auth.require("approval:read")
    _check_workspace(auth, workspace_id)
    return svc.get_approval_request(db, workspace_id, request_id)


@router.post(
    "/workspaces/{workspace_id}/approval-requests/{request_id}/approve",
    response_model=ApprovalRequestOut,
)
def approve(
    workspace_id: str,
    request_id: str,
    payload: ApprovePayload,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    auth.require("approval:decide")
    _check_workspace(auth, workspace_id)
    return svc.approve_request(db, workspace_id, request_id, auth.user_id, payload)


@router.post(
    "/workspaces/{workspace_id}/approval-requests/{request_id}/reject",
    response_model=ApprovalRequestOut,
)
def reject(
    workspace_id: str,
    request_id: str,
    payload: RejectPayload,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    auth.require("approval:decide")
    _check_workspace(auth, workspace_id)
    return svc.reject_request(db, workspace_id, request_id, auth.user_id, payload)


@router.post(
    "/workspaces/{workspace_id}/approval-requests/{request_id}/cancel",
    response_model=ApprovalRequestOut,
)
def cancel(
    workspace_id: str,
    request_id: str,
    payload: CancelPayload,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    auth.require("approval:cancel")
    _check_workspace(auth, workspace_id)
    return svc.cancel_request(db, workspace_id, request_id, auth.user_id, payload)


# ──────────────────────────────────────────────────────────────────────────────

def _check_workspace(auth: AuthContext, workspace_id: str) -> None:
    """Workspace isolation: acting user must belong to the requested workspace."""
    from fastapi import HTTPException, status as http_status
    if auth.workspace_id != workspace_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Access to this workspace is not allowed",
        )
