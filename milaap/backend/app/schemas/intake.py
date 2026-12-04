"""Validation and response models for cases and messaging."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import Sex
from app.models.message import MessageChannel, MessageDirection, MessagePurpose, MessageStatus
from app.models.missing_report import CaseSource, CaseStatus
from app.services.phones import normalize_pk_phone


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    direction: MessageDirection
    body: str
    purpose: MessagePurpose
    status: MessageStatus
    channel: MessageChannel
    error: str | None
    created_at: datetime


class CaseSummary(BaseModel):
    id: uuid.UUID
    case_no: str
    name: str | None
    age_years: int | None
    origin: str | None
    source: CaseSource
    status: CaseStatus
    phone_masked: str
    updated_at: datetime


class CaseOut(CaseSummary):
    sex: Sex
    origin_village: str | None
    origin_district: str | None
    last_seen_place: str | None
    last_seen_at: datetime | None
    clothing: str | None
    marks: str | None
    raw_text: str | None
    opted_out: bool
    closed_reason: str | None
    messages: list[MessageOut]


class CaseCreate(BaseModel):
    phone: str
    name: str | None = Field(default=None, max_length=120)
    age_years: int | None = Field(default=None, ge=0, le=120)
    sex: Sex = Sex.UNKNOWN
    origin_village: str | None = Field(default=None, max_length=120)
    origin_district: str | None = Field(default=None, max_length=120)
    last_seen_place: str | None = Field(default=None, max_length=240)
    last_seen_at: datetime | None = None
    clothing: str | None = Field(default=None, max_length=1000)
    marks: str | None = Field(default=None, max_length=1000)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("phone")
    @classmethod
    def valid_phone(cls, value: str) -> str:
        return normalize_pk_phone(value)


class CaseUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    age_years: int | None = Field(default=None, ge=0, le=120)
    sex: Sex | None = None
    origin_village: str | None = Field(default=None, max_length=120)
    origin_district: str | None = Field(default=None, max_length=120)
    last_seen_place: str | None = Field(default=None, max_length=240)
    last_seen_at: datetime | None = None
    clothing: str | None = Field(default=None, max_length=1000)
    marks: str | None = Field(default=None, max_length=1000)


class CloseCase(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class ManualMessage(BaseModel):
    text: str = Field(min_length=1, max_length=480)


class RevealPhone(BaseModel):
    phone: str


class InboundTest(BaseModel):
    from_: str = Field(alias="from")
    text: str = Field(min_length=1, max_length=2000)

    model_config = ConfigDict(populate_by_name=True)

    @field_validator("from_")
    @classmethod
    def valid_phone(cls, value: str) -> str:
        return normalize_pk_phone(value)


class CaseFilters:
    def __init__(
        self,
        status: Annotated[list[CaseStatus] | None, Query()] = None,
        source: CaseSource | None = None,
        q: Annotated[str | None, Query(max_length=120)] = None,
    ) -> None:
        self.status = status or []
        self.source = source
        self.q = q.strip() if q else None


class CaseSummaryCounts(BaseModel):
    by_status: dict[str, int]
    created_today: int


class WebhookAccepted(BaseModel):
    accepted: Literal[True] = True
