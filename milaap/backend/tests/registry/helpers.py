"""Shared helpers for registry tests.

Every private-fact answer used in these tests comes from ``secret_answer`` so the privacy
test can scan everything the run produced for all of them.
"""

import uuid
from typing import Any

import httpx

from app.models.user import User
from tests.factories import auth_headers

SECRET_ANSWERS: set[str] = set()

FOUND = "/api/v1/found-persons"


def secret_answer(label: str = "answer") -> str:
    """A distinctive answer that cannot appear in a response by coincidence."""
    value = f"{label}-{uuid.uuid4().hex[:12]}"
    SECRET_ANSWERS.add(value)
    return value


def person_body(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "name": "Muhammad Ali",
        "approx_age": 34,
        "sex": "male",
        "stated_village": "Johi",
        "stated_district": "Dadu",
        "clothing": "White shalwar kameez",
        "facts": [{"topic": "Mother's name", "answer": secret_answer()}],
    }
    body.update(overrides)
    return body


async def register(
    client: httpx.AsyncClient, user: User, expected_status: int = 201, **overrides: Any
) -> dict[str, Any]:
    response = await client.post(FOUND, json=person_body(**overrides), headers=auth_headers(user))
    assert response.status_code == expected_status, response.text
    data: dict[str, Any] = response.json().get("data", response.json())
    return data
