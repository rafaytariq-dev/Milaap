"""People registered at a camp as found without their family."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY, ENUM
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import SEX_TYPE, Sex
from app.models.mixins import Timestamps, UUIDPrimaryKey


class FoundStatus(enum.StrEnum):
    IN_CARE = "in_care"
    REUNITED = "reunited"
    TRANSFERRED = "transferred"


def _values(enum_class: type[enum.Enum]) -> list[str]:
    return [str(member.value) for member in enum_class]


# The PostgreSQL type is created by migration 0003_registry.
FOUND_STATUS_TYPE = ENUM(
    FoundStatus, name="found_status", create_type=False, values_callable=_values
)

# ``FP-0001``, ``FP-0002``, ... from the sequence ``found_person_ref_seq``; the function is
# created by migration 0003_registry, so concurrent inserts never share a number.
REF_NO_DEFAULT = text("found_person_next_ref()")


class FoundPerson(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "found_persons"
    __table_args__ = (
        CheckConstraint("approx_age BETWEEN 0 AND 100", name="approx_age_range"),
        Index("ix_found_persons_camp_id_status", "camp_id", "status"),
        Index(
            "ix_found_persons_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
        Index("ix_found_persons_name_variants", "name_variants", postgresql_using="gin"),
    )
    # Fetch ref_no and timestamps with RETURNING instead of a second query.
    __mapper_args__ = {"eager_defaults": True}  # noqa: RUF012

    ref_no: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False, server_default=REF_NO_DEFAULT
    )
    camp_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("camps.id", ondelete="RESTRICT"), nullable=False
    )
    registered_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # Computed by app.services.names; never typed by users.
    name_variants: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list, server_default=text("'{}'")
    )
    approx_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    age_is_estimate: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    sex: Mapped[Sex] = mapped_column(SEX_TYPE, nullable=False)
    stated_village: Mapped[str | None] = mapped_column(String(120), nullable=True)
    stated_district: Mapped[str | None] = mapped_column(String(120), nullable=True)
    clothing: Mapped[str | None] = mapped_column(String(500), nullable=True)
    marks: Mapped[str | None] = mapped_column(String(500), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_minor: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status: Mapped[FoundStatus] = mapped_column(
        FOUND_STATUS_TYPE,
        nullable=False,
        default=FoundStatus.IN_CARE,
        server_default=FoundStatus.IN_CARE.value,
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
