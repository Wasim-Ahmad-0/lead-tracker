from decimal import Decimal

SOURCE_SCORES: dict[str, int] = {
    "Referral": 25,
    "Website": 15,
    "LinkedIn": 10,
    "Cold Outreach": 5,
}

STAGE_SCORES: dict[str, int] = {
    "New": 5,
    "Contacted": 10,
    "Qualified": 15,
    "Proposal": 25,
}


def calculate_lead_score(
    *,
    source_name: str,
    stage: str,
    value_usd: Decimal | float,
    has_email: bool,
    has_phone: bool,
) -> int:
    normalized_stage = stage.strip()
    if normalized_stage == "Won":
        return 100
    if normalized_stage == "Lost":
        return 0

    score = 0
    score += SOURCE_SCORES.get(source_name.strip(), 5)
    score += STAGE_SCORES.get(normalized_stage, 0)

    usd = value_usd if isinstance(value_usd, Decimal) else Decimal(str(value_usd))
    if usd >= Decimal("5000.00"):
        score += 35
    elif usd >= Decimal("1000.00"):
        score += 20
    elif usd > Decimal("0.00"):
        score += 10

    if has_email:
        score += 10
    if has_phone:
        score += 5

    return min(score, 100)