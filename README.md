# Doctor Neon — HIMS Analytics Dashboard

A Streamlit dashboard built from the supplied `Doctor's Dashboard EDA.ipynb` and `hims(1).db`.

## Project structure

- `frontend.py` — Streamlit UI, filters, KPI cards and dashboard sections.
- `backend.py` — SQLite access, cleaning, KPI calculations, Plotly chart generation, statistical summaries and IQR outlier detection.
- `hims.db` — supplied SQLite dataset (patients + doctors tables).
- `requirements.txt` — Python dependencies.

## Features

### Dashboard charts carried over from the notebook
- Patient counts by gender, marital status, area, city, state, blood group, symptoms, current condition, allergies, previous surgery and department.
- India state choropleth (falls back to a ranked state bar chart if GeoJSON cannot be fetched).
- Department → allergy sunburst.
- Monthly patient-registration trend.
- Day-of-month registration trend.
- Age-group funnel.

### Statistical EDA section
- Numeric feature histograms, box plots and violin plots.
- IQR-based potential outlier counts and fences.
- Descriptive statistics.
- Missing-value and data-type report.
- Duplicate-row count.

### Privacy-conscious handling
The dashboard displays aggregate analytics and does not display patient names, contact details, Aadhaar numbers, policy numbers or doctor login credentials. The doctor directory view excludes its password column.

## Run locally

Python 3.10+ recommended.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
streamlit run frontend.py
```

Open the local URL printed by Streamlit (usually http://localhost:8501).

## Database

The included database is named `hims.db`. To use another compatible database, replace this file while keeping the expected `patients` and `doctors` tables and columns, or update `backend.py`.

## Important

This database contains sensitive health and personal information. Keep the project private, do not commit the database to a public repository, and do not deploy it publicly without appropriate authorization, access controls, and privacy/security review. This project is an analytics dashboard, not a clinical decision-support system.
# Doctor-s-Dashboard
# Doctor-s-Dashboard
# Doctor-s-Dashboard
