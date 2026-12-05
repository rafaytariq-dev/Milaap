"""Verification questions, coordinator approvals and scheduled reunifications."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import Timestamps, UUIDPrimaryKey


class VerificationResult(enum.StrEnum):
    PENDING = "pending"
    MATCH = "match"
    PARTIAL = "partial"
    NO_MATCH = "no_match"
    EXPIRED = "expired"


class ApprovalDecision(enum.StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"
    MORE_INFO = "more_info"


class ReunificationStatus(enum.StrEnum):
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


def _values(enum_class: type[enum.Enum]) -> list[str]:
    return [str(item.value) for item in enum_class]


VERIFICATION_RESULT_TYPE = ENUM(
    VerificationResult, name="verification_result", create_type=False, values_callable=_values
)
APPROVAL_DECISION_TYPE = ENUM(
    ApprovalDecision, name="approval_decision", create_type=False, values_callable=_values
)
REUNIFICATION_STATUS_TYPE = ENUM(
    ReunificationStatus, name="reunification_status", create_type=False, values_callable=_values
)


class Verification(UUIDPrimaryKey, Base):
    __tablename__ = "verifications"
    __table_args__ = (Index("ix_verifications_match_candidate_id", "match_candidate_id"),)

    match_candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("match_candidates.id", ondelete="CASCADE"), nullable=False
    )
    private_fact_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("private_facts.id", ondelete="CASCADE"), nullable=False
    )
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    question_message_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("messages.id", ondelete="RESTRICT"), nullable=False
    )
    reply_message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("messages.id", ondelete="SET NULL"), nullable=True
    )
    claimed_value: Mapped[str | None] = mapped_column(String(120), nullable=True)
    result: Mapped[VerificationResult] = mapped_column(
        VERIFICATION_RESULT_TYPE,
        nullable=False,
        default=VerificationResult.PENDING,
        server_default="pending",
    )
    asked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    graded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Approval(UUIDPrimaryKey, Base):
    __tablename__ = "approvals"
    __table_args__ = (
        UniqueConstraint(
            "match_candidate_id",
            "decided_by",
            name="uq_approvals_match_candidate_id_decided_by",
        ),
    )

    match_candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("match_candidates.id", ondelete="CASCADE"), nullable=False
    )
    decided_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    decision: Mapped[ApprovalDecision] = mapped_column(APPROVAL_DECISION_TYPE, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    meet_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Reunification(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "reunifications"
    __table_args__ = (
        UniqueConstraint("match_candidate_id", name="uq_reunifications_match_candidate_id"),
    )
    __mapper_args__ = {"eager_defaults": True}  # noqa: RUF012

    match_candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("match_candidates.id", ondelete="CASCADE"), nullable=False
    )
    camp_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("camps.id", ondelete="RESTRICT"), nullable=False
    )
    meet_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pickup_code_hash: Mapped[str] = mapped_column(Text, nullable=False)
    failed_code_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    status: Mapped[ReunificationStatus] = mapped_column(
        REUNIFICATION_STATUS_TYPE,
        nullable=False,
        default=ReunificationStatus.SCHEDULED,
        server_default="scheduled",
    )
    completed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        # Never include pickup_code_hash in logs or tracebacks.
        return f"Reunification(id={self.id!s}, status={self.status.value!r})"
