"""Encrypted reporter contact details."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import Timestamps, UUIDPrimaryKey


class Contact(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "contacts"

    phone_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    phone_enc: Mapped[str] = mapped_column(Text, nullable=False)
    phone_last4: Mapped[str] = mapped_column(String(4), nullable=False)
    language_pref: Mapped[str] = mapped_column(
        String(16), nullable=False, default="ur-roman", server_default="ur-roman"
    )
    opted_out: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
