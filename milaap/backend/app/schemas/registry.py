"""Request and response shapes for camps admin, staff accounts and the found-person registry.

Private-fact answers appear only in request bodies (``FactIn.answer``). No response model in
this module has a field that could carry an answer.
"""

import uuid
from datetime import datetime
from typing import Annotated, Self

from fastapi import Query
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
    model_validator,
)

from app.models.enums import Role, Sex
from app.models.found_person import FoundStatus
from app.schemas.common import Email

MIN_PASSWORD_LENGTH = 12
MAX_FACTS = 10

Name120 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Text500 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Topic = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Answer = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Password = Annotated[str, StringConstraints(min_length=MIN_PASSWORD_LENGTH, max_length=256)]
Age = Annotated[int, Field(ge=0, le=100)]


def _blank_to_none(value: object) -> object:
    if isinstance(value, str) and not value.strip():
        return None
    return value


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Camps -------------------------------------------------------------------------------


class CampCreate(_Strict):
    name: Name120
    district: Name120
    address_text: Text500 | None = None

    _blank = field_validator("address_text", mode="before")(_blank_to_none)


class CampUpdate(_Strict):
    name: Name120 | None = None
    district: Name120 | None = None
    address_text: Text500 | None = None

    _blank = field_validator("address_text", mode="before")(_blank_to_none)

    @model_validator(mode="after")
    def _no_null_required_fields(self) -> Self:
        for field in ("name", "district"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be empty.")
        return self


# --- Staff accounts ----------------------------------------------------------------------


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: Role
    camp_id: uuid.UUID | None
    camp_name: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


def _camp_required_for_volunteer(camp_id: uuid.UUID | None, role: Role | None) -> None:
    if role is Role.VOLUNTEER and camp_id is None:
        raise ValueError("Volunteers must belong to a camp.")


class UserCreate(_Strict):
    email: Email
    full_name: Name120
    role: Role
    camp_id: uuid.UUID | None = Field(default=None, validate_default=True)
    password: Password

    @field_validator("camp_id")
    @classmethod
    def _camp_for_volunteers(
        cls, value: uuid.UUID | None, info: ValidationInfo
    ) -> uuid.UUID | None:
        _camp_required_for_volunteer(value, info.data.get("role"))
        return value


class UserUpdate(_Strict):
    full_name: Name120 | None = None
    role: Role | None = None
    camp_id: uuid.UUID | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def _no_null_required_fields(self) -> Self:
        for field in ("full_name", "role", "is_active"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be empty.")
        return self


class PasswordReset(_Strict):
    password: Password


class UserFilters:
    """Query parameters for ``GET /users``."""

    def __init__(
        self,
        role: Role | None = None,
        camp_id: uuid.UUID | None = None,
        q: Annotated[str | None, Query(max_length=120)] = None,
    ) -> None:
        self.role = role
        self.camp_id = camp_id
        self.q = q.strip() if q and q.strip() else None


# --- Found persons -----------------------------------------------------------------------


class FactIn(_Strict):
    topic: Topic
    answer: Answer


class FactOut(BaseModel):
    """A private fact as the API shows it: the topic only, never the answer."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    topic: str
    created_at: datetime


class FactDeleted(BaseModel):
    id: uuid.UUID


_OPTIONAL_TEXT_FIELDS = (
    "name",
    "stated_village",
    "stated_district",
    "clothing",
    "marks",
    "notes",
)


class _PersonFields(_Strict):
    name: Name120 | None = None
    approx_age: Age | None = None
    age_is_estimate: bool = True
    sex: Sex = Sex.UNKNOWN
    # Only used when the age is unknown; otherwise derived from ``approx_age``.
    is_minor: bool = False
    stated_village: Name120 | None = None
    stated_district: Name120 | None = None
    clothing: Text500 | None = None
    marks: Text500 | None = None
    notes: Text500 | None = None

    _blank = field_validator(*_OPTIONAL_TEXT_FIELDS, mode="before")(_blank_to_none)


class FoundPersonCreate(_PersonFields):
    # Required for admins and coordinators; a volunteer's own camp is always used.
    camp_id: uuid.UUID | None = None
    facts: list[FactIn] = Field(default_factory=list, max_length=MAX_FACTS)


class FoundPersonUpdate(_Strict):
    """Only the fields present in the body change; ``null`` clears an optional field."""

    name: Name120 | None = None
    approx_age: Age | None = None
    age_is_estimate: bool | None = None
    sex: Sex | None = None
    is_minor: bool | None = None
    stated_village: Name120 | None = None
    stated_district: Name120 | None = None
    clothing: Text500 | None = None
    marks: Text500 | None = None
    notes: Text500 | None = None

    _blank = field_validator(*_OPTIONAL_TEXT_FIELDS, mode="before")(_blank_to_none)

    @model_validator(mode="after")
    def _no_null_required_fields(self) -> Self:
        for field in ("age_is_estimate", "sex", "is_minor"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be empty.")
        return self


class StatusChange(_Strict):
    status: FoundStatus
    note: Note


class FoundPersonSummary(BaseModel):
    id: uuid.UUID
    ref_no: str
    name: str | None
    approx_age: int | None
    age_is_estimate: bool
    sex: Sex
    is_minor: bool
    status: FoundStatus
    camp_id: uuid.UUID
    camp_name: str
    created_at: datetime


class FoundPersonOut(FoundPersonSummary):
    stated_village: str | None
    stated_district: str | None
    clothing: str | None
    marks: str | None
    notes: str | None
    expires_at: datetime | None
    updated_at: datetime
    registered_by: uuid.UUID
    registered_by_name: str
    facts: list[FactOut]


class FoundPersonFilters:
    """Query parameters for ``GET /found-persons``."""

    def __init__(
        self,
        camp_id: uuid.UUID | None = None,
        status: FoundStatus | None = None,
        is_minor: bool | None = None,
        min_age: Annotated[int | None, Query(ge=0, le=100)] = None,
        max_age: Annotated[int | None, Query(ge=0, le=100)] = None,
        q: Annotated[str | None, Query(max_length=120)] = None,
    ) -> None:
        self.camp_id = camp_id
        self.status = status
        self.is_minor = is_minor
        self.min_age = min_age
        self.max_age = max_age
        self.q = q.strip() if q and q.strip() else None
