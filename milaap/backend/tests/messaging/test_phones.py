import pytest

from app.core.errors import AppError
from app.services.phones import mask, normalize_pk_phone


@pytest.mark.parametrize(
    "raw",
    ["03001234567", "3001234567", "923001234567", "+92 300 1234567", "0300-1234567"],
)
def test_normalize_pk_phone(raw: str) -> None:
    assert normalize_pk_phone(raw) == "+923001234567"


@pytest.mark.parametrize(
    "raw", ["", "123", "0211234567", "+913001234567", "0300123456", "030012345678", "abc"]
)
def test_rejects_invalid_phone(raw: str) -> None:
    with pytest.raises(AppError) as caught:
        normalize_pk_phone(raw)
    assert caught.value.code == "invalid_phone"


def test_masks_phone() -> None:
    assert mask("+923001234567") == "+92 3•• •••4567"
