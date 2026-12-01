from datetime import UTC, datetime

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.currency import convert_to_usd
from app.models import Activity, FollowUp, Lead, Source
from app.schemas import LeadCreate, LeadUpdate
from app.scoring import calculate_lead_score


def create_source(db: Session, name: str, description: str | None = None) -> Source:
    source = Source(name=name.strip(), description=description)
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


def get_source(db: Session, source_id: int) -> Source | None:
    return db.get(Source, source_id)


def _recompute_lead_score(db: Session, lead: Lead) -> None:
    source = db.get(Source, lead.source_id)
    source_name = source.name if source else "Cold Outreach"
    lead.score = calculate_lead_score(
        source_name=source_name,
        stage=lead.stage,
        value_usd=lead.value_usd,
        has_email=bool(lead.email and lead.email.strip()),
        has_phone=bool(lead.phone and lead.phone.strip()),
    )


def create_lead(db: Session, payload: LeadCreate) -> Lead:
    value_usd = convert_to_usd(payload.value, payload.currency)
    lead = Lead(
        source_id=payload.source_id,
        name=payload.name.strip(),
        company=payload.company.strip() if payload.company else None,
        email=payload.email.strip() if payload.email else None,
        phone=payload.phone.strip() if payload.phone else None,
        stage=payload.stage,
        value=payload.value,
        currency=payload.currency,
        value_usd=value_usd,
        notes=payload.notes,
    )
    _recompute_lead_score(db, lead)
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead


def get_lead(db: Session, lead_id: int) -> Lead | None:
    return db.get(Lead, lead_id)


def list_leads(
    db: Session,
    *,
    stage: str | None = None,
    source_id: int | None = None,
    search: str | None = None,
) -> list[Lead]:
    query = db.query(Lead)
    if stage:
        query = query.filter(Lead.stage == stage)
    if source_id is not None:
        query = query.filter(Lead.source_id == source_id)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Lead.name.ilike(pattern),
                Lead.company.ilike(pattern),
                Lead.email.ilike(pattern),
            )
        )
    return query.order_by(Lead.id.desc()).all()


def update_lead(db: Session, lead_id: int, payload: LeadUpdate) -> Lead | None:
    lead = db.get(Lead, lead_id)
    if lead is None:
        return None

    updates = payload.model_dump(exclude_unset=True)
    old_stage = lead.stage

    if "name" in updates and updates["name"] is not None:
        lead.name = updates["name"].strip()
    if "company" in updates:
        lead.company = updates["company"].strip() if updates["company"] else None
    if "email" in updates:
        lead.email = updates["email"].strip() if updates["email"] else None
    if "phone" in updates:
        lead.phone = updates["phone"].strip() if updates["phone"] else None
    if "source_id" in updates and updates["source_id"] is not None:
        lead.source_id = updates["source_id"]
    if "stage" in updates and updates["stage"] is not None:
        lead.stage = updates["stage"]
    if "value" in updates and updates["value"] is not None:
        lead.value = updates["value"]
    if "currency" in updates and updates["currency"] is not None:
        lead.currency = updates["currency"]
    if "notes" in updates:
        lead.notes = updates["notes"]

    lead.value_usd = convert_to_usd(lead.value, lead.currency)
    _recompute_lead_score(db, lead)

    if lead.stage != old_stage:
        db.add(
            Activity(
                lead_id=lead.id,
                type="stage_change",
                summary=f"Stage changed from {old_stage} to {lead.stage}",
            )
        )

    db.commit()
    db.refresh(lead)
    return lead


def delete_lead(db: Session, lead_id: int) -> bool:
    lead = db.get(Lead, lead_id)
    if lead is None:
        return False
    db.delete(lead)
    db.commit()
    return True


def create_activity(
    db: Session,
    *,
    lead_id: int,
    activity_type: str,
    summary: str,
    occurred_at: datetime | None = None,
) -> Activity:
    activity = Activity(
        lead_id=lead_id,
        type=activity_type,
        summary=summary.strip(),
        occurred_at=occurred_at or datetime.now(UTC),
    )
    db.add(activity)
    db.commit()
    db.refresh(activity)
    return activity


def create_followup(
    db: Session,
    *,
    lead_id: int,
    due_date: datetime,
    note: str,
) -> FollowUp:
    followup = FollowUp(
        lead_id=lead_id,
        due_date=due_date,
        note=note.strip(),
        status="pending",
    )
    db.add(followup)
    db.commit()
    db.refresh(followup)
    return followup


def complete_followup(
    db: Session,
    followup_id: int,
    *,
    completed_at: datetime | None = None,
) -> FollowUp | None:
    followup = db.get(FollowUp, followup_id)
    if followup is None:
        return None
    followup.status = "completed"
    followup.completed_at = completed_at or datetime.now(UTC)
    db.commit()
    db.refresh(followup)
    return followup


def list_overdue_followups(
    db: Session,
    *,
    as_of: datetime | None = None,
) -> list[FollowUp]:
    reference_time = as_of or datetime.now(UTC)
    return (
        db.query(FollowUp)
        .filter(
            FollowUp.status == "pending",
            FollowUp.due_date <= reference_time,
        )
        .order_by(FollowUp.due_date.asc())
        .all()
    )