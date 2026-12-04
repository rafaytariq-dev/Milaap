"""Relief camps where found people are registered and staff work."""

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import Timestamps, UUIDPrimaryKey


class Camp(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "camps"

    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    district: Mapped[str] = mapped_column(String(120), nullable=False)
    address_text: Mapped[str | None] = mapped_column(Text, nullable=True)
