"""Response envelopes, pagination and field types shared by every endpoint."""

import re
from typing import Annotated

from fastapi import Query
from pydantic import AfterValidator, BaseModel, StringConstraints

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalise_email(value: str) -> str:
    email = value.strip().lower()
    if not _EMAIL_PATTERN.fullmatch(email):
        raise ValueError("Enter a valid email address.")
    return email


Email = Annotated[str, StringConstraints(max_length=254), AfterValidator(_normalise_email)]
"""An email address, trimmed and lowercased."""


class Envelope[T](BaseModel):
    data: T


class PageMeta(BaseModel):
    page: int
    page_size: int
    total: int


class Page[T](BaseModel):
    data: list[T]
    meta: PageMeta


class PageParams:
    """Dependency: ``?page=`` (from 1) and ``?page_size=`` (1-100, default 20)."""

    def __init__(
        self,
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    ) -> None:
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size

    def meta(self, total: int) -> PageMeta:
        return PageMeta(page=self.page, page_size=self.page_size, total=total)
