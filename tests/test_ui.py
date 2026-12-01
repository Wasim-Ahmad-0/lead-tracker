from decimal import Decimal

import pytest
from sqlalchemy.orm import sessionmaker

from app.crud import create_followup, create_lead, create_source
from app.database import Base, create_db_engine
from app.schemas import LeadCreate
from app.ui import format_currency_usd, get_dashboard_snapshot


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


def test_format_currency_usd():
    assert format_currency_usd(Decimal("1250.5")) == "$1,250.50"
    assert format_currency_usd(0) == "$0.00"


def test_dashboard_snapshot_returns_counts_and_overdue(db_session):
    src = create_source(db_session, name="Referral")
    lead = create_lead(
        db_session,
        LeadCreate(source_id=src.id, name="Priya Sharma", value=Decimal(3000), currency="USD"),
    )
    create_followup(
        db_session,
        lead_id=lead.id,
        due_date=db_session.query(LeadCreate).first() if False else __import__("datetime").datetime(2020, 1, 1, tzinfo=__import__("datetime").timezone.utc),
        note="Send proposal",
    )

    snapshot = get_dashboard_snapshot(db_session)
    assert snapshot["total_leads"] == 1
    assert len(snapshot["overdue_followups"]) == 1
    assert "New" in snapshot["pipeline_summary"]