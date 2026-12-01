from decimal import Decimal

import pytest
from sqlalchemy.orm import sessionmaker

from app.crud import create_lead, create_source
from app.database import Base, create_db_engine
from app.reports import get_pipeline_summary, get_source_conversion_report
from app.schemas import LeadCreate


@pytest.fixture
def db_session():
    engine = create_db_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_pipeline_summary_counts_and_sums_usd(db_session):
    src = create_source(db_session, name="LinkedIn")
    create_lead(
        db_session,
        LeadCreate(source_id=src.id, name="Lead 1", stage="New", value=Decimal(1000), currency="USD"),
    )
    create_lead(
        db_session,
        LeadCreate(source_id=src.id, name="Lead 2", stage="New", value=Decimal(2000), currency="USD"),
    )
    create_lead(
        db_session,
        LeadCreate(source_id=src.id, name="Lead 3", stage="Won", value=Decimal(5000), currency="USD"),
    )

    summary = get_pipeline_summary(db_session)
    assert summary["New"]["count"] == 2
    assert summary["New"]["total_value_usd"] == Decimal("3000.00")
    assert summary["Won"]["count"] == 1
    assert summary["Won"]["total_value_usd"] == Decimal("5000.00")


def test_source_conversion_report_calculates_win_rate(db_session):
    linkedin = create_source(db_session, name="LinkedIn")
    referral = create_source(db_session, name="Referral")

    create_lead(db_session, LeadCreate(source_id=linkedin.id, name="A", stage="Won", value=Decimal(4000)))
    create_lead(db_session, LeadCreate(source_id=linkedin.id, name="B", stage="Lost", value=Decimal(1000)))
    create_lead(db_session, LeadCreate(source_id=referral.id, name="C", stage="Qualified", value=Decimal(3000)))

    report = {row["source"]: row for row in get_source_conversion_report(db_session)}
    assert report["LinkedIn"]["total_leads"] == 2
    assert report["LinkedIn"]["won_leads"] == 1
    assert report["LinkedIn"]["win_rate_pct"] == Decimal("50.0")
    assert report["Referral"]["total_leads"] == 1
    assert report["Referral"]["won_leads"] == 0
    assert report["Referral"]["win_rate_pct"] == Decimal("0.0")