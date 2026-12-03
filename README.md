# Lead Tracker

A lightweight CRM / opportunity tracker built with **FastAPI**, **SQLAlchemy 2.x**, and **Streamlit** to capture leads or job opportunities in one place, track pipeline stages, schedule follow-ups, score leads automatically, import CSVs, and view conversion and pipeline reports.

## Key Features
- **Lead & Source Management:** Create, update, filter, search, and delete leads across acquisition sources (`New` → `Contacted` → `Qualified` → `Proposal` → `Won` / `Lost`).
- **Automated Lead Scoring & Currency Normalization:** Rule-based lead scoring and multi-currency conversion to USD (`Decimal` precision).
- **Follow-Up Scheduling:** Schedule follow-ups, mark them complete, and surface overdue follow-ups.
- **CSV Import & Sample Data:** Bulk import leads via CSV with row-level error reporting, plus `data/sample_leads.csv` and `scripts/seed_leads.py` for instant testing.
- **Pipeline & Conversion Reports:** Stage counts, total pipeline value in USD, and source win-rate analytics.

## Setup (3 Commands)
```bash
git clone [https://github.com/Wasim-Ahmad-0/lead-tracker.git](https://github.com/Wasim-Ahmad-0/lead-tracker.git)
cd lead-tracker
pip install -r requirements.txt