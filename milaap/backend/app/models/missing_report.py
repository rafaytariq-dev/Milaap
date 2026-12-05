"""A family member reported missing by SMS or at the desk."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import ARRAY, ENUM
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import SEX_TYPE, Sex
from app.models.mixins import Timestamps, UUIDPrimaryKey


class CaseSource(enum.StrEnum):
    SMS = "sms"
    DESK = "desk"


class CaseStatus(enum.StrEnum):
    RECEIVED = "received"
    NEEDS_INFO = "needs_info"
    SEARCHING = "searching"
    NO_MATCH_WATCHING = "no_match_watching"
    CANDIDATE_FOUND = "candidate_found"
    VERIFYING = "verifying"
    AWAITING_APPROVAL = "awaiting_approval"
    REUNIFICATION_SENT = "reunification_sent"
    REUNITED = "reunited"
    ESCALATED = "escalated"
    CLOSED = "closed"


def _values(enum_class: type[enum.Enum]) -> list[str]:
    return [str(item.value) for item in enum_class]


CASE_SOURCE_TYPE = ENUM(CaseSource, name="case_source", create_type=False, values_callable=_values)
CASE_STATUS_TYPE = ENUM(CaseStatus, name="case_status", create_type=False, values_callable=_values)


class MissingReport(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "missing_reports"
    __table_args__ = (
        Index("ix_missing_reports_status", "status"),
        Index("ix_missing_reports_contact_id", "contact_id"),
        Index(
            "ix_missing_reports_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
    )
    __mapper_args__ = {"eager_defaults": True}  # noqa: RUF012

    case_no: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False, server_default=text("case_next_no()")
    )
    contact_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contacts.id"), nullable=False)
    source: Mapped[CaseSource] = mapped_column(CASE_SOURCE_TYPE, nullable=False)
    status: Mapped[CaseStatus] = mapped_column(
        CASE_STATUS_TYPE, nullable=False, default=CaseStatus.RECEIVED, server_default="received"
    )
    name: Mapped[str | None] = mapped_column(String(120))
    name_variants: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list, server_default=text("'{}'")
    )
    age_years: Mapped[int | None] = mapped_column(Integer)
    sex: Mapped[Sex] = mapped_column(SEX_TYPE, nullable=False, default=Sex.UNKNOWN)
    origin_village: Mapped[str | None] = mapped_column(String(120))
    origin_district: Mapped[str | None] = mapped_column(String(120))
    last_seen_place: Mapped[str | None] = mapped_column(String(240))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    clothing: Mapped[str | None] = mapped_column(Text)
    marks: Mapped[str | None] = mapped_column(Text)
    raw_text: Mapped[str | None] = mapped_column(Text)
    extraction_confidence: Mapped[float | None] = mapped_column(Float)
    followups_asked: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    edited_by_staff: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list, server_default=text("'{}'")
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    closed_reason: Mapped[str | None] = mapped_column(Text)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
