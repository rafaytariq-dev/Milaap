"""Facts only a found person's real family would know, used to verify a claimed match.

The answer is stored encrypted (``answer_enc``) plus a keyed hash of its normalised form
(``answer_key``) so code can compare a reply without decrypting. Neither is ever returned by
the API, logged, or sent to a language model.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import UUIDPrimaryKey


class PrivateFact(UUIDPrimaryKey, Base):
    __tablename__ = "private_facts"
    __mapper_args__ = {"eager_defaults": True}  # noqa: RUF012

    found_person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("found_persons.id", ondelete="CASCADE"), nullable=False, index=True
    )
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    answer_enc: Mapped[str] = mapped_column(Text, nullable=False)
    answer_key: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    def __repr__(self) -> str:
        # Never include the encrypted answer or its key in logs and tracebacks.
        return f"PrivateFact(id={self.id!s}, topic={self.topic!r})"
