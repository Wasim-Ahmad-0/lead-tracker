from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import sessionmaker

from app.crud import (
    create_activity,
    create_lead,
    create_source,
    delete_lead,
    get_lead,
    list_leads,
    update_lead,
)
from app.database import Base, create_db_engine
from app.models import Activity
from app.schemas import LeadCreate, LeadUpdate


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


def test_create_lead_computes_value_usd_and_score(db_session):
    source = create_source(db_session, name="Referral", description="Warm intro")
    lead = create_lead(
        db_session,
        LeadCreate(
            source_id=source.id,
            name="Neha Verma",
            company="FinPulse",
            email="neha@finpulse.in",
            phone="+91-9876543210",
            value=Decimal("100000.00"),
            currency="INR",
        ),
    )

    assert lead.id is not None
    assert lead.value_usd == Decimal("1200.00")
    assert lead.score > 0
    assert lead.stage == "New"


def test_stage_change_logs_activity_and_updates_score(db_session):
    source = create_source(db_session, name="LinkedIn")
    lead = create_lead(
        db_session,
        LeadCreate(source_id=source.id, name="Rohan Das", stage="New"),
    )
    initial_score = lead.score

    updated = update_lead(
        db_session,
        lead.id,
        LeadUpdate(stage="Proposal", value=Decimal("6000.00"), currency="USD"),
    )
    assert updated is not None
    assert updated.stage == "Proposal"
    assert updated.score > initial_score

    activities = db_session.query(Activity).filter(Activity.lead_id == lead.id).all()
    assert len(activities) == 1
    assert activities[0].type == "stage_change"
    assert "New" in activities[0].summary
    assert "Proposal" in activities[0].summary


def test_search_and_delete_lead(db_session):
    source = create_source(db_session, name="Website")
    lead_a = create_lead(
        db_session, LeadCreate(source_id=source.id, name="Karan Kapoor", company="Acme")
    )
    create_lead(
        db_session, LeadCreate(source_id=source.id, name="Maya Nair", company="Beta")
    )
    create_activity(
        db_session,
        lead_id=lead_a.id,
        activity_type="call",
        summary="Discovery call",
        occurred_at=datetime.now(UTC) - timedelta(hours=1),
    )

    results = list_leads(db_session, search="Karan")
    assert len(results) == 1
    assert results[0].id == lead_a.id

    assert delete_lead(db_session, lead_a.id) is True
    assert get_lead(db_session, lead_a.id) is None
    assert db_session.query(Activity).count() == 0


def test_negative_value_rejected_by_schema():
    with pytest.raises(ValidationError):
        LeadCreate(source_id=1, name="Bad Lead", value=Decimal("-50.00"))