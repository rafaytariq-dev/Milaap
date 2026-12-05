"""Agent runs, step logs and deterministic match candidates."""

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ENUM, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import Timestamps, UUIDPrimaryKey


class AgentName(enum.StrEnum):
    INTAKE = "intake"
    VERIFICATION = "verification"


class AgentRunStatus(enum.StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    ESCALATED = "escalated"
    FAILED = "failed"
    FALLBACK = "fallback"


class AgentStepKind(enum.StrEnum):
    PLAN = "plan"
    MODEL_OUTPUT = "model_output"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    GUARD = "guard"
    ERROR = "error"
    FALLBACK = "fallback"


class MatchStatus(enum.StrEnum):
    PROPOSED = "proposed"
    VERIFYING = "verifying"
    VERIFIED = "verified"
    REJECTED = "rejected"
    APPROVED = "approved"
    SUPERSEDED = "superseded"


def _values(enum_class: type[enum.Enum]) -> list[str]:
    return [str(item.value) for item in enum_class]


AGENT_NAME_TYPE = ENUM(AgentName, name="agent_name", create_type=False, values_callable=_values)
AGENT_RUN_STATUS_TYPE = ENUM(
    AgentRunStatus, name="agent_run_status", create_type=False, values_callable=_values
)
AGENT_STEP_KIND_TYPE = ENUM(
    AgentStepKind, name="agent_step_kind", create_type=False, values_callable=_values
)
MATCH_STATUS_TYPE = ENUM(
    MatchStatus, name="match_status", create_type=False, values_callable=_values
)


class AgentRun(UUIDPrimaryKey, Base):
    __tablename__ = "agent_runs"
    __table_args__ = (
        Index("ix_agent_runs_missing_report_id_started_at", "missing_report_id", "started_at"),
    )

    agent: Mapped[AgentName] = mapped_column(AGENT_NAME_TYPE, nullable=False)
    missing_report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("missing_reports.id", ondelete="CASCADE"), nullable=False
    )
    trigger: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[AgentRunStatus] = mapped_column(
        AGENT_RUN_STATUS_TYPE,
        nullable=False,
        default=AgentRunStatus.RUNNING,
        server_default="running",
    )
    provider: Mapped[str | None] = mapped_column(String(64))
    model: Mapped[str | None] = mapped_column(String(120))
    tokens_in: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    tokens_out: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)


class AgentStep(UUIDPrimaryKey, Base):
    __tablename__ = "agent_steps"
    __table_args__ = (UniqueConstraint("run_id", "seq", name="uq_agent_steps_run_id_seq"),)

    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[AgentStepKind] = mapped_column(AGENT_STEP_KIND_TYPE, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MatchCandidate(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "match_candidates"
    __table_args__ = (
        UniqueConstraint(
            "missing_report_id",
            "found_person_id",
            name="uq_match_candidates_missing_report_id_found_person_id",
        ),
        Index("ix_match_candidates_status", "status"),
    )
    __mapper_args__ = {"eager_defaults": True}  # noqa: RUF012

    missing_report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("missing_reports.id", ondelete="CASCADE"), nullable=False
    )
    found_person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("found_persons.id", ondelete="CASCADE"), nullable=False
    )
    score: Mapped[float] = mapped_column(Numeric(5, 4), nullable=False)
    factors: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[MatchStatus] = mapped_column(
        MATCH_STATUS_TYPE, nullable=False, default=MatchStatus.PROPOSED, server_default="proposed"
    )
