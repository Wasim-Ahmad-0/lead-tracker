from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.crud import (
    complete_followup,
    create_lead,
    list_leads,
    list_overdue_followups,
    update_lead,
)
from app.csv_import import import_leads_from_csv
from app.database import Base, engine, get_db
from app.models import Source
from app.reports import get_pipeline_summary, get_source_conversion_report
from app.schemas import LeadCreate, LeadUpdate

TWO_PLACES = Decimal("0.01")


def format_currency_usd(amount: Decimal | float | str) -> str:
    value = amount if isinstance(amount, Decimal) else Decimal(str(amount))
    quantized = value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    return f"${quantized:,.2f}"


def get_dashboard_snapshot(db: Session) -> dict:
    leads = list_leads(db)
    overdue = list_overdue_followups(db)
    pipeline = get_pipeline_summary(db)
    sources_report = get_source_conversion_report(db)
    total_pipeline_usd = sum(
        (Decimal(str(row["total_value_usd"])) for row in pipeline.values()),
        Decimal("0.00"),
    ).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    return {
        "total_leads": len(leads),
        "overdue_count": len(overdue),
        "overdue_followups": overdue,
        "total_pipeline_usd": total_pipeline_usd,
        "pipeline_summary": pipeline,
        "sources_report": sources_report,
        "leads": leads,
    }


def render_dashboard() -> None:
    import streamlit as st

    Base.metadata.create_all(bind=engine)
    st.set_page_config(page_title="Lead Tracker", layout="wide")
    st.title("Lead Tracker")

    db_gen = get_db()
    db = next(db_gen)
    try:
        snapshot = get_dashboard_snapshot(db)

        col1, col2, col3 = st.columns(3)
        col1.metric("Total Leads", snapshot["total_leads"])
        col2.metric("Pipeline Value (USD)", format_currency_usd(snapshot["total_pipeline_usd"]))
        col3.metric("Overdue Follow-Ups", snapshot["overdue_count"])

        st.subheader("Overdue Follow-Ups")
        if snapshot["overdue_followups"]:
            for fu in snapshot["overdue_followups"]:
                c1, c2 = st.columns([4, 1])
                c1.write(f"Lead #{fu.lead_id} — {fu.note} (Due: {fu.due_date})")
                if c2.button("Complete", key=f"complete_fu_{fu.id}"):
                    complete_followup(db, fu.id)
                    st.rerun()
        else:
            st.info("No overdue follow-ups.")

        st.subheader("Add New Lead")
        sources = db.query(Source).order_by(Source.name.asc()).all()
        if sources:
            source_map = {s.name: s.id for s in sources}
            with st.form("create_lead_form"):
                name = st.text_input("Lead Name *")
                company = st.text_input("Company")
                email = st.text_input("Email")
                phone = st.text_input("Phone")
                source_name = st.selectbox("Source", list(source_map.keys()))
                stage = st.selectbox(
                    "Stage",
                    ["New", "Contacted", "Qualified", "Proposal", "Won", "Lost"],
                )
                value = st.number_input("Deal Value", min_value=0.0, value=0.0, step=100.0)
                currency = st.selectbox("Currency", ["USD", "INR", "EUR", "GBP"])
                notes = st.text_area("Notes")
                submitted = st.form_submit_button("Create Lead")

                if submitted and name.strip():
                    create_lead(
                        db,
                        LeadCreate(
                            source_id=source_map[source_name],
                            name=name.strip(),
                            company=company.strip() or None,
                            email=email.strip() or None,
                            phone=phone.strip() or None,
                            stage=stage,  # type: ignore[arg-type]
                            value=Decimal(str(value)),
                            currency=currency,  # type: ignore[arg-type]
                            notes=notes.strip() or None,
                        ),
                    )
                    st.success("Lead created.")
                    st.rerun()
        else:
            st.warning("Create a Source via API or database first to add leads.")

        st.subheader("Leads Pipeline")
        stage_filter = st.selectbox(
            "Filter by Stage",
            ["All", "New", "Contacted", "Qualified", "Proposal", "Won", "Lost"],
        )
        search_query = st.text_input("Search leads (name, company, email)")
        filtered_leads = list_leads(
            db,
            stage=None if stage_filter == "All" else stage_filter,
            search=search_query or None,
        )
        for lead in filtered_leads:
            st.write(
                f"**{lead.name}** ({lead.company or 'No company'}) — "
                f"Stage: `{lead.stage}` | Score: `{lead.score}` | "
                f"Value: `{format_currency_usd(lead.value_usd)}`"
            )
            new_stage = st.selectbox(
                f"Move stage for {lead.name}",
                ["New", "Contacted", "Qualified", "Proposal", "Won", "Lost"],
                index=["New", "Contacted", "Qualified", "Proposal", "Won", "Lost"].index(lead.stage),
                key=f"stage_{lead.id}",
            )
            if new_stage != lead.stage:
                update_lead(db, lead.id, LeadUpdate(stage=new_stage))  # type: ignore[arg-type]
                st.rerun()

        st.subheader("Import Leads from CSV")
        uploaded_csv = st.file_uploader("Upload CSV", type=["csv"])
        if uploaded_csv is not None and st.button("Import CSV"):
            csv_text = uploaded_csv.getvalue().decode("utf-8-sig")
            import_result = import_leads_from_csv(db, csv_text)
            st.success(f"Imported {import_result.imported_count} leads.")
            for err in import_result.errors:
                st.error(err)

        st.subheader("Reports")
        st.json(
            {
                "pipeline_summary": {
                    k: {"count": v["count"], "total_value_usd": str(v["total_value_usd"])}
                    for k, v in snapshot["pipeline_summary"].items()
                },
                "sources_report": [
                    {**row, "win_rate_pct": str(row["win_rate_pct"]), "total_value_usd": str(row["total_value_usd"])}
                    for row in snapshot["sources_report"]
                ],
            }
        )
    finally:
        try:
            next(db_gen)
        except StopIteration:
            pass


if __name__ == "__main__":
    render_dashboard()