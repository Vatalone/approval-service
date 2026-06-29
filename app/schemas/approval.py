from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.models.approval import RequestStatus, SourceType


# ──────────────────────────────────────────────────────────
# Request creation
# ──────────────────────────────────────────────────────────

class ApprovalRequestCreate(BaseModel):
    source_type: SourceType
    source_id: str
    title: str
    description: Optional[str] = None
    reviewer_user_ids: List[str] = Field(default_factory=list)
    idempotency_key: Optional[str] = None


# ──────────────────────────────────────────────────────────
# Decision payloads
# ──────────────────────────────────────────────────────────

class ApprovePayload(BaseModel):
    comment: Optional[str] = None


class RejectPayload(BaseModel):
    reason: str


class CancelPayload(BaseModel):
    reason: str


# ──────────────────────────────────────────────────────────
# Response schemas  (no secrets / tokens / storage keys)
# ──────────────────────────────────────────────────────────

class ReviewerOut(BaseModel):
    reviewer_user_id: str

    model_config = {"from_attributes": True}


class AuditEntryOut(BaseModel):
    id: str
    actor_id: str
    action: str
    comment: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class ApprovalRequestOut(BaseModel):
    id: str
    workspace_id: str
    source_type: SourceType
    source_id: str
    title: str
    description: Optional[str]
    status: RequestStatus
    created_by: str
    created_at: datetime
    updated_at: datetime
    reviewers: List[ReviewerOut] = []
    audit_entries: List[AuditEntryOut] = []

    model_config = {"from_attributes": True}


class ApprovalRequestList(BaseModel):
    items: List[ApprovalRequestOut]
    total: int
