from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import sessionmaker

from app.crud import (
    complete_followup,
    create_followup,
    create_lead,
    create_source,
    list_overdue_followups,
)
from app.database import Base, create_db_engine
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


def test_create_and_list_overdue_followups(db_session):
    source = create_source(db_session, name="LinkedIn")
    lead = create_lead(db_session, LeadCreate(source_id=source.id, name="Ananya Rao"))

    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    overdue = create_followup(
        db_session,
        lead_id=lead.id,
        due_date=now - timedelta(days=1),
        note="Follow up on deck",
    )
    upcoming = create_followup(
        db_session,
        lead_id=lead.id,
        due_date=now + timedelta(days=3),
        note="Check in next week",
    )

    overdue_items = list_overdue_followups(db_session, as_of=now)
    assert [item.id for item in overdue_items] == [overdue.id]
    assert upcoming.id not in [item.id for item in overdue_items]


def test_completing_followup_removes_from_overdue(db_session):
    source = create_source(db_session, name="Referral")
    lead = create_lead(db_session, LeadCreate(source_id=source.id, name="Vikram Sen"))

    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    followup = create_followup(
        db_session,
        lead_id=lead.id,
        due_date=now - timedelta(hours=4),
        note="Send contract",
    )

    completed = complete_followup(db_session, followup.id, completed_at=now)
    assert completed is not None
    assert completed.status == "completed"
    completed_ts = (
        completed.completed_at.replace(tzinfo=UTC)
        if completed.completed_at is not None and completed.completed_at.tzinfo is None
        else completed.completed_at
    )
    assert completed_ts == now
    assert list_overdue_followups(db_session, as_of=now) == []


def test_completing_missing_followup_returns_none(db_session):
    assert complete_followup(db_session, 9999) is None