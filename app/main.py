from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.crud import (
    complete_followup,
    create_activity,
    create_followup,
    create_lead,
    create_source,
    delete_lead,
    get_lead,
    list_leads,
    list_overdue_followups,
    update_lead,
)
from app.csv_import import import_leads_from_csv
from app.database import Base, engine, get_db
from app.reports import get_pipeline_summary, get_source_conversion_report
from app.schemas import (
    ActivityCreate,
    ActivityResponse,
    CsvImportResponse,
    FollowUpCreate,
    FollowUpResponse,
    LeadCreate,
    LeadResponse,
    LeadUpdate,
    SourceCreate,
    SourceResponse,
)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Lead Tracker API", version="0.1.0")


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/sources", response_model=SourceResponse, status_code=status.HTTP_201_CREATED)
def post_source(payload: SourceCreate, db: Session = Depends(get_db)) -> SourceResponse:
    try:
        return create_source(db, name=payload.name, description=payload.description)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail="Source already exists") from exc


@app.post("/leads", response_model=LeadResponse, status_code=status.HTTP_201_CREATED)
def post_lead(payload: LeadCreate, db: Session = Depends(get_db)) -> LeadResponse:
    try:
        return create_lead(db, payload)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail="Invalid source_id") from exc


@app.get("/leads", response_model=list[LeadResponse])
def get_leads(
    stage: str | None = Query(default=None),
    source_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[LeadResponse]:
    return list_leads(db, stage=stage, source_id=source_id, search=search)


@app.get("/leads/{lead_id}", response_model=LeadResponse)
def get_lead_by_id(lead_id: int, db: Session = Depends(get_db)) -> LeadResponse:
    lead = get_lead(db, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead


@app.patch("/leads/{lead_id}", response_model=LeadResponse)
def patch_lead(
    lead_id: int,
    payload: LeadUpdate,
    db: Session = Depends(get_db),
) -> LeadResponse:
    try:
        lead = update_lead(db, lead_id, payload)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail="Invalid source_id") from exc
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead


@app.delete("/leads/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_lead(lead_id: int, db: Session = Depends(get_db)) -> None:
    deleted = delete_lead(db, lead_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Lead not found")


@app.post(
    "/leads/{lead_id}/activities",
    response_model=ActivityResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_activity(
    lead_id: int,
    payload: ActivityCreate,
    db: Session = Depends(get_db),
) -> ActivityResponse:
    if get_lead(db, lead_id) is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    return create_activity(
        db,
        lead_id=lead_id,
        activity_type=payload.type,
        summary=payload.summary,
        occurred_at=payload.occurred_at,
    )


@app.post("/followups", response_model=FollowUpResponse, status_code=status.HTTP_201_CREATED)
def post_followup(payload: FollowUpCreate, db: Session = Depends(get_db)) -> FollowUpResponse:
    try:
        return create_followup(
            db,
            lead_id=payload.lead_id,
            due_date=payload.due_date,
            note=payload.note,
        )
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail="Invalid lead_id") from exc


@app.get("/followups/overdue", response_model=list[FollowUpResponse])
def get_overdue_followups(db: Session = Depends(get_db)) -> list[FollowUpResponse]:
    return list_overdue_followups(db)


@app.post("/followups/{followup_id}/complete", response_model=FollowUpResponse)
def mark_followup_complete(
    followup_id: int,
    db: Session = Depends(get_db),
) -> FollowUpResponse:
    followup = complete_followup(db, followup_id)
    if followup is None:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    return followup


@app.post("/leads/import-csv", response_model=CsvImportResponse)
async def import_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> CsvImportResponse:
    raw_bytes = await file.read()
    try:
        csv_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV file must be UTF-8 encoded") from exc

    result = import_leads_from_csv(db, csv_text)
    return CsvImportResponse(imported_count=result.imported_count, errors=result.errors)


@app.get("/reports/pipeline")
def pipeline_report(db: Session = Depends(get_db)):
    return get_pipeline_summary(db)


@app.get("/reports/sources")
def sources_report(db: Session = Depends(get_db)):
    return get_source_conversion_report(db)