"""Login and the signed-in user."""

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import Role
from app.schemas.common import Email


class CurrentUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: Role
    camp_id: uuid.UUID | None


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=256)


class LoginResult(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105  (OAuth token type, not a secret)
    expires_in: int
    user: CurrentUser
