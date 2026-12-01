from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Lead, Source
from app.schemas import PipelineStage

ONE_DECIMAL = Decimal("0.1")
TWO_PLACES = Decimal("0.01")

ALL_STAGES: tuple[PipelineStage, ...] = (
    "New",
    "Contacted",
    "Qualified",
    "Proposal",
    "Won",
    "Lost",
)


def get_pipeline_summary(db: Session) -> dict[str, dict[str, int | Decimal]]:
    rows = (
        db.query(
            Lead.stage,
            func.count(Lead.id),
            func.coalesce(func.sum(Lead.value_usd), Decimal("0.00")),
        )
        .group_by(Lead.stage)
        .all()
    )

    summary: dict[str, dict[str, int | Decimal]] = {
        stage: {"count": 0, "total_value_usd": Decimal("0.00")}
        for stage in ALL_STAGES
    }

    for stage, count, total_usd in rows:
        quantized_usd = Decimal(str(total_usd)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        summary[stage] = {
            "count": int(count),
            "total_value_usd": quantized_usd,
        }

    return summary


def get_source_conversion_report(db: Session) -> list[dict[str, int | str | Decimal]]:
    sources = db.query(Source).order_by(Source.name.asc()).all()
    report: list[dict[str, int | str | Decimal]] = []

    for source in sources:
        leads = db.query(Lead).filter(Lead.source_id == source.id).all()
        total_leads = len(leads)
        won_leads = sum(1 for lead in leads if lead.stage == "Won")
        total_value_usd = sum(
            (Decimal(str(lead.value_usd)) for lead in leads),
            Decimal("0.00"),
        ).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

        if total_leads > 0:
            win_rate_pct = (
                (Decimal(won_leads) * Decimal(100)) / Decimal(total_leads)
            ).quantize(ONE_DECIMAL, rounding=ROUND_HALF_UP)
        else:
            win_rate_pct = Decimal("0.0")

        report.append(
            {
                "source": source.name,
                "total_leads": total_leads,
                "won_leads": won_leads,
                "win_rate_pct": win_rate_pct,
                "total_value_usd": total_value_usd,
            }
        )

    return report