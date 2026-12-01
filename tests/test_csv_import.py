from decimal import Decimal

import pytest
from sqlalchemy.orm import sessionmaker

from app.csv_import import import_leads_from_csv
from app.database import Base, create_db_engine
from app.models import Lead, Source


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


def test_import_valid_csv_creates_sources_and_leads(db_session):
    csv_content = (
        "name,company,email,phone,source,stage,value,currency,notes\n"
        "Arjun Nair,NovaAI,arjun@novaai.io,+91-9811122233,LinkedIn,Qualified,5000,USD,Inbound founder\n"
        "Meera Iyer,CraftWorks,meera@craftworks.in,,Referral,New,100000,INR,Warm intro\n"
    )

    result = import_leads_from_csv(db_session, csv_content)

    assert result.imported_count == 2
    assert result.errors == []
    assert db_session.query(Source).count() == 2
    assert db_session.query(Lead).count() == 2

    nova_lead = db_session.query(Lead).filter(Lead.name == "Arjun Nair").one()
    assert nova_lead.value_usd == Decimal("5000.00")
    assert nova_lead.score > 0


def test_import_reuses_existing_source_case_insensitively(db_session):
    db_session.add(Source(name="LinkedIn"))
    db_session.commit()

    csv_content = (
        "name,source,value,currency\n"
        "Kabir Joshi,linkedin,1500,USD\n"
    )

    result = import_leads_from_csv(db_session, csv_content)
    assert result.imported_count == 1
    assert db_session.query(Source).count() == 1


def test_import_collects_row_errors_without_aborting_valid_rows(db_session):
    csv_content = (
        "name,source,value,currency\n"
        "Valid Lead,Website,2000,USD\n"
        ",Website,2000,USD\n"
        "Bad Currency Lead,Website,-10,USD\n"
    )

    result = import_leads_from_csv(db_session, csv_content)
    assert result.imported_count == 1
    assert len(result.errors) == 2
    assert db_session.query(Lead).count() == 1