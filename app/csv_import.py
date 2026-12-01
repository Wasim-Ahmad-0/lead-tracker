import csv
import io
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.crud import create_lead
from app.models import Source
from app.schemas import LeadCreate


@dataclass
class CsvImportResult:
    imported_count: int = 0
    errors: list[str] = field(default_factory=list)


def _get_or_create_source(db: Session, raw_source: str | None) -> Source:
    cleaned = (raw_source or "CSV Import").strip()
    if not cleaned:
        cleaned = "CSV Import"

    existing = (
        db.query(Source)
        .filter(Source.name.ilike(cleaned))
        .first()
    )
    if existing is not None:
        return existing

    source = Source(name=cleaned)
    db.add(source)
    db.flush()
    return source


def import_leads_from_csv(db: Session, csv_text: str) -> CsvImportResult:
    result = CsvImportResult()
    reader = csv.DictReader(io.StringIO(csv_text))

    for row_number, row in enumerate(reader, start=2):
        try:
            raw_value = (row.get("value") or "0").strip()
            value = Decimal(raw_value or "0")

            raw_currency = (row.get("currency") or "USD").strip().upper() or "USD"
            raw_stage = (row.get("stage") or "New").strip() or "New"

            source = _get_or_create_source(db, row.get("source"))

            payload = LeadCreate(
                source_id=source.id,
                name=(row.get("name") or "").strip(),
                company=(row.get("company") or "").strip() or None,
                email=(row.get("email") or "").strip() or None,
                phone=(row.get("phone") or "").strip() or None,
                stage=raw_stage,  # type: ignore[arg-type]
                value=value,
                currency=raw_currency,  # type: ignore[arg-type]
                notes=(row.get("notes") or "").strip() or None,
            )

            create_lead(db, payload)
            result.imported_count += 1
        except (InvalidOperation, ValidationError, ValueError) as exc:
            db.rollback()
            result.errors.append(f"Row {row_number}: {exc}")

    return result