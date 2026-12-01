from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.database import Base, create_db_engine
from app.models import Activity, FollowUp, Lead, Source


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


def test_create_source_and_lead_defaults(db_session):
    source = Source(name="LinkedIn", description="Inbound DMs")
    db_session.add(source)
    db_session.commit()

    lead = Lead(
        source_id=source.id,
        name="Aarav Mehta",
        company="BrightLabs",
        email="aarav@brightlabs.io",
        value=Decimal("2500.00"),
        value_usd=Decimal("2500.00"),
    )
    db_session.add(lead)
    db_session.commit()
    db_session.refresh(lead)

    assert lead.id is not None
    assert lead.stage == "New"
    assert lead.currency == "USD"
    assert lead.score == 0
    assert lead.source.name == "LinkedIn"


def test_source_name_must_be_unique(db_session):
    db_session.add(Source(name="Referral"))
    db_session.commit()

    db_session.add(Source(name="Referral"))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_deleting_lead_cascades_activities_and_followups(db_session):
    source = Source(name="Website")
    db_session.add(source)
    db_session.commit()

    lead = Lead(source_id=source.id, name="Priya Sharma")
    db_session.add(lead)
    db_session.commit()

    activity = Activity(lead_id=lead.id, type="call", summary="Intro call")
    followup = FollowUp(
        lead_id=lead.id,
        due_date=datetime.now(UTC) + timedelta(days=2),
        note="Send proposal",
    )
    db_session.add_all([activity, followup])
    db_session.commit()

    db_session.delete(lead)
    db_session.commit()

    assert db_session.query(Activity).count() == 0
    assert db_session.query(FollowUp).count() == 0