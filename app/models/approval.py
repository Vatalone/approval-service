import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column, String, Text, DateTime, Enum as SAEnum,
    ForeignKey, UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


def _now():
    return datetime.now(timezone.utc)


def _uuid():
    return str(uuid.uuid4())


class SourceType(str, enum.Enum):
    publication = "publication"
    scenario = "scenario"
    edit = "edit"
    external = "external"


class RequestStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, nullable=False, index=True)
    source_type = Column(SAEnum(SourceType), nullable=False)
    source_id = Column(String, nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    status = Column(SAEnum(RequestStatus), nullable=False, default=RequestStatus.pending)

    # Idempotency: one request per (workspace, source_type, source_id) while pending
    # Duplicate prevention via unique key on idempotency_key
    idempotency_key = Column(String, nullable=True, unique=True, index=True)

    created_by = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)

    reviewers = relationship(
        "ApprovalReviewer", back_populates="request", cascade="all, delete-orphan"
    )
    audit_entries = relationship(
        "AuditEntry", back_populates="request", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint(
            "workspace_id", "source_type", "source_id",
            name="uq_active_request",
        ),
    )


class ApprovalReviewer(Base):
    __tablename__ = "approval_reviewers"

    id = Column(String, primary_key=True, default=_uuid)
    request_id = Column(String, ForeignKey("approval_requests.id"), nullable=False, index=True)
    reviewer_user_id = Column(String, nullable=False)

    request = relationship("ApprovalRequest", back_populates="reviewers")

    __table_args__ = (
        UniqueConstraint("request_id", "reviewer_user_id", name="uq_reviewer_per_request"),
    )


class AuditEntry(Base):
    __tablename__ = "audit_entries"

    id = Column(String, primary_key=True, default=_uuid)
    request_id = Column(String, ForeignKey("approval_requests.id"), nullable=False, index=True)
    actor_id = Column(String, nullable=False)
    action = Column(String, nullable=False)   # created / approved / rejected / cancelled
    comment = Column(Text, nullable=True)     # approve comment or reject/cancel reason
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)

    request = relationship("ApprovalRequest", back_populates="audit_entries")
