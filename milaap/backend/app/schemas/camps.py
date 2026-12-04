"""Relief camps as returned by the API."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CampOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    district: str
    address_text: str | None
    created_at: datetime
    updated_at: datetime
