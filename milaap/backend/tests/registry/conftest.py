import pytest

_DATABASE_FIXTURES = frozenset({"client", "db_session"})


@pytest.fixture(autouse=True)
def _clean_database(request: pytest.FixtureRequest) -> None:
    """Tests that touch the database start from empty tables; pure tests skip the round trip.

    Synchronous on purpose: pytest-asyncio runs the async ``clean_db`` fixture itself.
    """
    if _DATABASE_FIXTURES & set(request.fixturenames):
        request.getfixturevalue("clean_db")
