"""Clean database per test in tests/agents/."""

import pytest


@pytest.fixture(autouse=True)
def _clean_database(clean_db: None) -> None:
    _ = clean_db
