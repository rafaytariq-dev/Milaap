"""Inbound and outbound SMS thread entries."""

import enum
import uuid

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import Timestamps, UUIDPrimaryKey


class MessageDirection(enum.StrEnum):
    IN = "in"
    OUT = "out"


class MessagePurpose(enum.StrEnum):
    INTAKE = "intake"
    FOLLOWUP = "followup"
    VERIFICATION = "verification"
    REUNIFICATION = "reunification"
    CONFIRM = "confirm"
    ACK = "ack"
    MANUAL = "manual"
    OTHER = "other"


class MessageStatus(enum.StrEnum):
    RECEIVED = "received"
    QUEUED = "queued"
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"


class MessageChannel(enum.StrEnum):
    GATEWAY = "gateway"
    TEST = "test"


def _enum_type(cls: type[enum.Enum], name: str) -> ENUM:
    return ENUM(cls, name=name, create_type=False, values_callable=lambda c: [x.value for x in c])


class Message(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_report_created", "missing_report_id", "created_at"),)

    direction: Mapped[MessageDirection] = mapped_column(
        _enum_type(MessageDirection, "message_direction")
    )
    contact_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contacts.id"), nullable=False)
    missing_report_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("missing_reports.id"))
    body: Mapped[str] = mapped_column(Text, nullable=False)
    purpose: Mapped[MessagePurpose] = mapped_column(_enum_type(MessagePurpose, "message_purpose"))
    status: Mapped[MessageStatus] = mapped_column(_enum_type(MessageStatus, "message_status"))
    channel: Mapped[MessageChannel] = mapped_column(_enum_type(MessageChannel, "message_channel"))
    gateway_message_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    error: Mapped[str | None] = mapped_column(Text)
    sent_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
