"""
Backend layer for Doctor Neon Dashboard.
Loads the supplied HIMS SQLite database, applies safe aggregate analytics,
and builds all Plotly figures. No patient-level identifiers are exposed.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB = BASE_DIR / "hims.db"

NEON = ["#00F5FF", "#B026FF", "#FF2E93", "#39FF14", "#FFB000", "#6C63FF"]


def get_connection(db_path: Optional[str] = None):
    path = Path(db_path) if db_path else DEFAULT_DB
    if not path.exists():
        raise FileNotFoundError(
            f"Database not found at {path}. Place your SQLite file at {DEFAULT_DB.name}."
        )
    return sqlite3.connect(str(path))


def load_data(db_path: Optional[str] = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load patients and doctor directory. Credentials are never selected."""
    with get_connection(db_path) as conn:
        patients = pd.read_sql_query('SELECT * FROM "patients"', conn)
        doctors = pd.read_sql_query(
            'SELECT doctor_id, doctor_name, department, specialty, room FROM "doctors"',
            conn,
        )
    return patients, doctors


def prepare_patients(df: pd.DataFrame) -> pd.DataFrame:
    data = df.copy()
    for col in data.select_dtypes(include="object").columns:
        data[col] = data[col].replace(r"^\s*$", np.nan, regex=True)
    for col in ["gender", "marital_status", "area", "city", "state", "blood_group",
                "symptoms", "current_condition", "allergies", "previous_surgery",
                "department", "has_insurance", "insurance_provider", "preferred_doctor"]:
        if col in data:
            data[col] = data[col].astype("string").str.strip()
    if "created_at" in data:
        data["created_at"] = pd.to_datetime(data["created_at"], errors="coerce")
    if "appointment_date" in data:
        data["appointment_date_parsed"] = pd.to_datetime(
            data["appointment_date"], errors="coerce", dayfirst=True
        )
    if "age" in data:
        data["age"] = pd.to_numeric(data["age"], errors="coerce")
    if "symptom_duration" in data:
        data["symptom_days"] = (
            data["symptom_duration"].astype("string")
            .str.extract(r"(\d+(?:\.\d+)?)", expand=False)
            .pipe(pd.to_numeric, errors="coerce")
        )
    return data


def apply_filters(df: pd.DataFrame, departments=None, genders=None,
                  states=None, date_range=None) -> pd.DataFrame:
    out = df.copy()
    if departments and "department" in out:
        out = out[out["department"].isin(departments)]
    if genders and "gender" in out:
        out = out[out["gender"].isin(genders)]
    if states and "state" in out:
        out = out[out["state"].isin(states)]
    if date_range and len(date_range) == 2 and "created_at" in out:
        start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1]) + pd.Timedelta(days=1)
        out = out[out["created_at"].between(start, end, inclusive="left")]
    return out


def get_kpis(df: pd.DataFrame) -> dict:
    total = int(df["patient_id"].nunique()) if "patient_id" in df else len(df)
    avg_age = float(df["age"].mean()) if "age" in df else np.nan
    insured = np.nan
    if "has_insurance" in df and len(df):
        normalized = df["has_insurance"].astype("string").str.lower()
        valid = normalized.isin(["yes", "no"])
        if valid.any():
            insured = float((normalized[valid] == "yes").mean() * 100)
    providers = int(df["insurance_provider"].replace("", np.nan).nunique()) if "insurance_provider" in df else 0
    departments = int(df["department"].nunique()) if "department" in df else 0
    doctors = int(df["preferred_doctor"].nunique()) if "preferred_doctor" in df else 0
    symptom_days = float(df["symptom_days"].mean()) if "symptom_days" in df else np.nan
    return {
        "Total patients": total,
        "Average age": round(avg_age, 1) if pd.notna(avg_age) else np.nan,
        "Insured patients": round(insured, 1) if pd.notna(insured) else np.nan,
        "Insurance providers": providers,
        "Departments": departments,
        "Preferred doctors": doctors,
        "Avg. symptom duration (days)": round(symptom_days, 1) if pd.notna(symptom_days) else np.nan,
    }


def _style(fig, height=360):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(8,12,24,0.78)",
        font=dict(family="Inter, Arial", color="#E8F7FF"),
        height=height,
        margin=dict(l=18, r=18, t=55, b=24),
        title_font=dict(size=16, color="#F4F8FF"),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor="#10182B", font_color="#FFFFFF"),
    )
    fig.update_xaxes(gridcolor="rgba(125,155,190,0.13)", zerolinecolor="rgba(125,155,190,0.2)")
    fig.update_yaxes(gridcolor="rgba(125,155,190,0.13)", zerolinecolor="rgba(125,155,190,0.2)")
    return fig


def categorical_chart(df: pd.DataFrame, column: str):
    if column not in df or df[column].dropna().empty:
        return _style(go.Figure().add_annotation(text="No data available", showarrow=False))
    counts = df[column].fillna("Unknown").astype(str).value_counts().head(20).sort_values()
    fig = go.Figure(go.Bar(
        x=counts.values, y=counts.index, orientation="h",
        marker=dict(color=counts.values, colorscale=[[0, "#174A72"], [0.55, "#00CFEA"], [1, "#B026FF"]]),
        text=counts.values, textposition="outside",
    ))
    fig.update_layout(title=f"Patients by {column.replace('_', ' ').title()}", xaxis_title="Unique records", yaxis_title="")
    return _style(fig, max(320, min(520, 250 + len(counts) * 18)))


def state_choropleth(df: pd.DataFrame):
    if "state" not in df or df["state"].dropna().empty:
        return _style(go.Figure().add_annotation(text="No state data available", showarrow=False))
    states = df.groupby("state", dropna=True)["patient_id"].nunique().reset_index(name="patients")
    states["state"] = states["state"].astype(str).str.strip().str.title()
    geojson_url = "https://raw.githubusercontent.com/geohacker/india/master/state/india_state.geojson"
    try:
        import requests
        geojson = requests.get(geojson_url, timeout=5).json()
        fig = px.choropleth(
            states, geojson=geojson, locations="state", featureidkey="properties.NAME_1",
            color="patients", hover_name="state", color_continuous_scale=["#14213D", "#00D9FF", "#B026FF"],
        )
        fig.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)")
        fig.update_layout(title="Patient distribution across Indian states", height=470)
        return _style(fig, 470)
    except Exception:
        fig = go.Figure(go.Bar(
            x=states.sort_values("patients", ascending=True)["patients"],
            y=states.sort_values("patients", ascending=True)["state"],
            orientation="h", marker_color="#00D9FF"
        ))
        fig.update_layout(title="Patients by state (map unavailable — showing ranked view)", xaxis_title="Unique patients")
        return _style(fig, 420)


def sunburst_chart(df: pd.DataFrame):
    required = {"department", "allergies", "patient_id"}
    if not required.issubset(df.columns):
        return _style(go.Figure().add_annotation(text="Required columns unavailable", showarrow=False))
    grouped = df.groupby(["department", "allergies"], dropna=False)["patient_id"].nunique().reset_index(name="patients")
    grouped["department"] = grouped["department"].fillna("Unknown")
    grouped["allergies"] = grouped["allergies"].fillna("Unknown")
    fig = px.sunburst(grouped, path=["department", "allergies"], values="patients",
                      color="patients", color_continuous_scale=["#14213D", "#00D9FF", "#B026FF"])
    fig.update_layout(title="Department → allergy composition")
    return _style(fig, 430)


def monthly_trend(df: pd.DataFrame):
    valid = df.dropna(subset=["created_at"]).copy()
    if valid.empty:
        return _style(go.Figure().add_annotation(text="No valid creation dates", showarrow=False))
    valid["month"] = valid["created_at"].dt.to_period("M").astype(str)
    grouped = valid.groupby("month")["patient_id"].nunique().reset_index(name="patients")
    fig = px.line(grouped, x="month", y="patients", markers=True, title="Monthly patient registrations")
    fig.update_traces(line=dict(color="#00E5FF", width=3), marker=dict(size=8, color="#B026FF"))
    return _style(fig)


def daily_trend(df: pd.DataFrame):
    valid = df.dropna(subset=["created_at"]).copy()
    if valid.empty:
        return _style(go.Figure().add_annotation(text="No valid creation dates", showarrow=False))
    valid["day"] = valid["created_at"].dt.day
    grouped = valid.groupby("day")["patient_id"].nunique().reset_index(name="patients")
    fig = px.line(grouped, x="day", y="patients", markers=True, title="Registrations by day of month")
    fig.update_traces(line=dict(color="#FF2E93", width=3), marker=dict(size=7, color="#00E5FF"))
    return _style(fig)


def age_funnel(df: pd.DataFrame):
    if "age" not in df or df["age"].dropna().empty:
        return _style(go.Figure().add_annotation(text="No age data available", showarrow=False))
    ages = pd.to_numeric(df["age"], errors="coerce")
    labels = ["0–17", "18–34", "35–49", "50–64", "65+"]
    bins = [0, 18, 35, 50, 65, np.inf]
    cats = pd.cut(ages, bins=bins, labels=labels, right=False)
    counts = cats.value_counts(sort=False).reset_index()
    counts.columns = ["age_group", "patients"]
    fig = px.funnel(counts, x="patients", y="age_group", title="Patient distribution by age group",
                    color="age_group", color_discrete_sequence=NEON)
    return _style(fig)


def numeric_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.select_dtypes(include=np.number).columns
            if not c.lower().endswith("_id") and c.lower() not in {"patient_id"}]


def distribution_chart(df: pd.DataFrame, column: str, chart_type: str = "Histogram"):
    values = pd.to_numeric(df[column], errors="coerce").dropna()
    if values.empty:
        return _style(go.Figure().add_annotation(text="No numeric values available", showarrow=False))
    if chart_type == "Box plot":
        fig = px.box(values, points="outliers", title=f"{column} — box plot", color_discrete_sequence=["#00E5FF"])
    elif chart_type == "Violin plot":
        fig = px.violin(values, box=True, points="all", title=f"{column} — violin plot", color_discrete_sequence=["#B026FF"])
    else:
        fig = px.histogram(values, nbins=30, title=f"{column} — distribution", color_discrete_sequence=["#00D9FF"])
        fig.update_layout(xaxis_title=column, yaxis_title="Frequency")
    return _style(fig)


def outlier_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for col in numeric_columns(df):
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        if s.empty:
            continue
        q1, q3 = s.quantile([0.25, 0.75])
        iqr = q3 - q1
        low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        mask = (s < low) | (s > high)
        rows.append({
            "Feature": col, "Valid values": int(s.size), "Q1": q1, "Median": s.median(),
            "Q3": q3, "IQR": iqr, "Lower fence": low, "Upper fence": high,
            "Outliers": int(mask.sum()), "Outlier %": round(float(mask.mean() * 100), 2),
        })
    return pd.DataFrame(rows)


def descriptive_statistics(df: pd.DataFrame) -> pd.DataFrame:
    nums = numeric_columns(df)
    if not nums:
        return pd.DataFrame()
    return df[nums].describe().T.reset_index(names="Feature")


def data_quality(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "Column": df.columns,
        "Data type": [str(t) for t in df.dtypes],
        "Missing": [int(df[c].isna().sum()) for c in df.columns],
        "Missing %": [round(float(df[c].isna().mean() * 100), 2) for c in df.columns],
        "Unique values": [int(df[c].nunique(dropna=True)) for c in df.columns],
    })


def duplicate_count(df: pd.DataFrame) -> int:
    return int(df.duplicated().sum())
