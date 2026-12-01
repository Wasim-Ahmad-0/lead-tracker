from decimal import Decimal

from app.scoring import calculate_lead_score


def test_won_lead_scores_100():
    score = calculate_lead_score(
        source_name="Cold Outreach",
        stage="Won",
        value_usd=Decimal("0.00"),
        has_email=False,
        has_phone=False,
    )
    assert score == 100


def test_lost_lead_scores_0():
    score = calculate_lead_score(
        source_name="Referral",
        stage="Lost",
        value_usd=Decimal("10000.00"),
        has_email=True,
        has_phone=True,
    )
    assert score == 0


def test_active_lead_score_combines_factors_and_caps_at_100():
    # Referral (25) + Proposal (25) + >=5000 USD (35) + email (10) + phone (5) = 100
    score = calculate_lead_score(
        source_name="Referral",
        stage="Proposal",
        value_usd=Decimal("5000.00"),
        has_email=True,
        has_phone=True,
    )
    assert score == 100


def test_mid_tier_lead_score():
    # LinkedIn (10) + Qualified (15) + 2500 USD (20) + email only (10) = 55
    score = calculate_lead_score(
        source_name="LinkedIn",
        stage="Qualified",
        value_usd=Decimal("2500.00"),
        has_email=True,
        has_phone=False,
    )
    assert score == 55