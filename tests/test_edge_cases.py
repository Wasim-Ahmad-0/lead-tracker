from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.crud import create_lead, create_source, list_leads
from app.csv_import import import_leads_from_csv
from app.database import Base, get_db
from app.main import app
from app.schemas import LeadCreate


def _make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    return SessionLocal()


def test_api_not_found_and_invalid_inputs():
    db = _make_session()

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)

        assert client.get("/leads/99999").status_code == 404
        assert client.patch("/leads/99999", json={"stage": "Won"}).status_code == 404
        assert client.delete("/leads/99999").status_code == 404
        assert client.post("/followups/99999/complete").status_code == 404

        # Invalid currency/value should fail Pydantic validation with 422
        invalid_lead = client.post(
            "/leads",
            json={
                "source_id": 1,
                "name": "Invalid Lead",
                "value": "-500.00",
                "currency": "INVALID",
            },
        )
        assert invalid_lead.status_code == 422
    finally:
        app.dependency_overrides.clear()
        db.close()


def test_lead_search_and_stage_filters():
    db = _make_session()
    try:
        src = create_source(db, name="Referral", description="Word of mouth")
        create_lead(
            db,
            LeadCreate(
                source_id=src.id,
                name="Alice Wonder",
                company="WonderCorp",
                email="alice@wondercorp.example",
                stage="Qualified",
                value=Decimal(5000),
                currency="USD",
            ),
        )
        create_lead(
            db,
            LeadCreate(
                source_id=src.id,
                name="Bob Stone",
                company="StoneLogistics",
                email="bob@stonelogistics.example",
                stage="New",
                value=Decimal(2000),
                currency="USD",
            ),
        )

        assert len(list_leads(db, search="WonderCorp")) == 1
        assert len(list_leads(db, search="bob@stonelogistics.example")) == 1
        assert len(list_leads(db, stage="Qualified")) == 1
        assert len(list_leads(db, stage="Qualified", search="Alice")) == 1
        assert len(list_leads(db, stage="Won")) == 0
    finally:
        db.close()


def test_csv_import_reports_invalid_rows_without_crashing():
    db = _make_session()
    try:
        csv_text = (
            "name,company,email,phone,source,stage,value,currency,notes\n"
            "Valid Lead,Acme,valid@acme.io,12345,Website,New,1500,USD,Good row\n"
            "Bad Currency Lead,Acme,badcurr@acme.io,12345,Website,New,1500,INVALID,Bad currency\n"
            "Bad Value Lead,Acme,badval@acme.io,12345,Website,New,not_a_number,USD,Bad number\n"
        )
        result = import_leads_from_csv(db, csv_text)
        assert result.imported_count == 1
        assert len(result.errors) == 2
    finally:
        db.close()