from decimal import Decimal

import pytest

from app.currency import convert_to_usd


def test_usd_returns_quantized_amount():
    assert convert_to_usd(Decimal(2500), "USD") == Decimal("2500.00")


def test_lowercase_currency_code_is_supported():
    assert convert_to_usd(Decimal(1000), "inr") > Decimal("0.00")


def test_zero_amount():
    assert convert_to_usd(Decimal(0), "EUR") == Decimal("0.00")


def test_unsupported_currency_raises_value_error():
    with pytest.raises(ValueError):
        convert_to_usd(Decimal(100), "XYZ")