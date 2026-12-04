import pytest


@pytest.fixture(autouse=True)
def _clean_database(clean_db: None) -> None:
    """Every kernel test starts from empty tables."""
