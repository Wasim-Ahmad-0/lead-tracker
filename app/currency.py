from decimal import ROUND_HALF_UP, Decimal

TWO_PLACES = Decimal("0.01")

# Static fallback exchange rates relative to 1 USD for deterministic offline conversion.
CURRENCY_TO_USD_RATES: dict[str, Decimal] = {
    "USD": Decimal("1.00"),
    "INR": Decimal("0.012"),
    "EUR": Decimal("1.08"),
    "GBP": Decimal("1.27"),
}


def convert_to_usd(amount: Decimal | float | str, currency: str = "USD") -> Decimal:
    code = currency.strip().upper()
    if code not in CURRENCY_TO_USD_RATES:
        raise ValueError(f"Unsupported currency code: {currency}")

    decimal_amount = amount if isinstance(amount, Decimal) else Decimal(str(amount))
    usd_value = decimal_amount * CURRENCY_TO_USD_RATES[code]
    return usd_value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)