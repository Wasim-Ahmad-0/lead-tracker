from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool

from app.database import Base, create_db_engine, get_db
from app.main import app


@pytest.fixture
def client():
    engine = create_db_engine(
        "sqlite:///:memory:",
    )
    # Replace with a shared in-memory engine using StaticPool so TestClient and app share tables.
    engine.dispose()
    test_engine = create_db_engine("sqlite://")
    test_engine.dispose()

    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker as _sessionmaker

    shared_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(shared_engine, "connect")
    def _fk_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=shared_engine)
    TestingSessionLocal = _sessionmaker(autocommit=False, autoflush=False, bind=shared_engine)

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    shared_engine.dispose()


def test_health_and_lead_crud_flow(client: TestClient):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    src_resp = client.post("/sources", json={"name": "Referral", "description": "Warm intro"})
    assert src_resp.status_code == 201
    source_id = src_resp.json()["id"]

    create_resp = client.post(
        "/leads",
        json={
            "source_id": source_id,
            "name": "Aarav Mehta",
            "company": "FinPulse",
            "email": "aarav@finpulse.in",
            "value": "4000.00",
            "currency": "USD",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    lead_id = created["id"]
    assert Decimal(created["value_usd"]) == Decimal("4000.00")

    patch_resp = client.patch(f"/leads/{lead_id}", json={"stage": "Won"})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["stage"] == "Won"
    assert patch_resp.json()["score"] == 100

    del_resp = client.delete(f"/leads/{lead_id}")
    assert del_resp.status_code == 204
    assert client.get(f"/leads/{lead_id}").status_code == 404


def test_followups_csv_and_reports_endpoints(client: TestClient):
    src_resp = client.post("/sources", json={"name": "LinkedIn"})
    source_id = src_resp.json()["id"]

    lead_resp = client.post(
        "/leads",
        json={"source_id": source_id, "name": "Diya Sen", "value": "2000", "currency": "USD"},
    )
    lead_id = lead_resp.json()["id"]

    past_due = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    fu_resp = client.post(
        "/followups",
        json={"lead_id": lead_id, "due_date": past_due, "note": "Follow up"},
    )
    assert fu_resp.status_code == 201
    fu_id = fu_resp.json()["id"]

    overdue_resp = client.get("/followups/overdue")
    assert overdue_resp.status_code == 200
    assert any(item["id"] == fu_id for item in overdue_resp.json())

    done_resp = client.post(f"/followups/{fu_id}/complete")
    assert done_resp.status_code == 200
    assert done_resp.json()["status"] == "completed"

    csv_payload = "name,source,value,currency\nNikhil Rao,Website,1500,USD\n"
    import_resp = client.post(
        "/leads/import-csv",
        files={"file": ("leads.csv", csv_payload, "text/csv")},
    )
    assert import_resp.status_code == 200
    assert import_resp.json()["imported_count"] == 1

    pipeline_resp = client.get("/reports/pipeline")
    assert pipeline_resp.status_code == 200
    assert "New" in pipeline_resp.json()

    sources_report_resp = client.get("/reports/sources")
    assert sources_report_resp.status_code == 200
    assert len(sources_report_resp.json()) >= 2