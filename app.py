import streamlit as st
import pandas as pd
import numpy as np

from backend import (
    load_data, prepare_patients, apply_filters, get_kpis, categorical_chart,
    state_choropleth, sunburst_chart, monthly_trend, daily_trend, age_funnel,
    numeric_columns, distribution_chart, outlier_summary, descriptive_statistics,
    data_quality, duplicate_count
)

st.set_page_config(page_title="Doctor Neon | HIMS Analytics", page_icon="✚",
                   layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
:root { --cyan:#00E5FF; --purple:#B026FF; --pink:#FF2E93; --green:#39FF14; }
html, body, [data-testid="stAppViewContainer"] { background:#070A12; color:#EAF6FF; font-family:Inter,sans-serif; }
[data-testid="stHeader"] { background:rgba(0,0,0,0); }
[data-testid="stSidebar"] { background:linear-gradient(180deg,#0B1020,#080B14); border-right:1px solid #17243B; }
.block-container { padding-top:1.6rem; max-width:1600px; }
h1,h2,h3 { color:#F4FAFF !important; letter-spacing:-.4px; }
.hero { padding:24px 28px; border:1px solid #17374B; border-radius:18px;
        background:radial-gradient(ellipse at 5% 0%,rgba(0,229,255,.14),transparent 42%),
                   radial-gradient(ellipse at 95% 100%,rgba(176,38,255,.16),transparent 40%),#0C1221;
        box-shadow:0 0 28px rgba(0,229,255,.07); margin-bottom:20px; }
.hero-kicker { color:#00E5FF; font-size:12px; font-weight:800; letter-spacing:2px; text-transform:uppercase; }
.hero-title { font-size:32px; font-weight:800; margin:5px 0 2px; color:#F5FBFF; }
.hero-sub { color:#8EA8C4; font-size:14px; }
.kpi { background:linear-gradient(145deg,#101A2D,#0B1120); border:1px solid #1A3550;
       border-radius:15px; padding:17px 18px; min-height:112px; box-shadow:0 0 18px rgba(0,229,255,.04); }
.kpi-label { color:#8EA8C4; font-size:12px; font-weight:600; text-transform:uppercase; letter-spacing:1px; }
.kpi-value { color:#00E5FF; font-size:27px; font-weight:800; margin-top:8px; }
.section-tag { color:#00E5FF; font-size:11px; font-weight:800; letter-spacing:2px; text-transform:uppercase; }
div[data-testid="stPlotlyChart"] { border:1px solid #15283D; border-radius:14px; padding:5px; background:#090F1C; }
.stTabs [data-baseweb="tab-list"] { gap:8px; }
.stTabs [data-baseweb="tab"] { background:#10182A; border-radius:9px 9px 0 0; color:#9AB2CC; padding:10px 18px; }
.stTabs [aria-selected="true"] { color:#00E5FF !important; border-bottom:2px solid #00E5FF; }
.stButton button { background:linear-gradient(90deg,#00BFD8,#7D35D8); color:white; border:0; border-radius:9px; }
div[data-testid="stDataFrame"] { border:1px solid #19314A; border-radius:10px; }
small, .muted { color:#8EA8C4; }
hr { border-color:#18283C; }
</style>
""", unsafe_allow_html=True)

@st.cache_data(show_spinner="Loading HIMS database…")
def get_data():
    patients, doctors = load_data()
    return prepare_patients(patients), doctors

try:
    raw_df, doctors_df = get_data()
except Exception as exc:
    st.error(f"Could not load the database: {exc}")
    st.info("Place your SQLite database beside frontend.py and name it hims.db.")
    st.stop()

st.sidebar.markdown("## ✚ DOCTOR NEON")
st.sidebar.caption("HIMS · ANALYTICS CONSOLE")
st.sidebar.markdown("---")
st.sidebar.markdown("### Filter records")

departments_all = sorted(raw_df["department"].dropna().astype(str).unique()) if "department" in raw_df else []
genders_all = sorted(raw_df["gender"].dropna().astype(str).unique()) if "gender" in raw_df else []
states_all = sorted(raw_df["state"].dropna().astype(str).unique()) if "state" in raw_df else []
sel_dept = st.sidebar.multiselect("Department", departments_all, default=departments_all)
sel_gender = st.sidebar.multiselect("Gender", genders_all, default=genders_all)
sel_state = st.sidebar.multiselect("State", states_all, default=states_all)

date_range = None
if "created_at" in raw_df and raw_df["created_at"].notna().any():
    min_date = raw_df["created_at"].min().date()
    max_date = raw_df["created_at"].max().date()
    picked = st.sidebar.date_input("Registration date", value=(min_date, max_date),
                                   min_value=min_date, max_value=max_date)
    if isinstance(picked, (tuple, list)) and len(picked) == 2:
        date_range = picked

filtered = apply_filters(raw_df, sel_dept, sel_gender, sel_state, date_range)
st.sidebar.markdown("---")
st.sidebar.caption(f"Showing **{len(filtered):,}** of **{len(raw_df):,}** records")
if st.sidebar.button("↻ Reset cached data", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

st.markdown("""
<div class="hero">
  <div class="hero-kicker">Hospital intelligence · live workspace</div>
  <div class="hero-title">DOCTOR NEON <span style="color:#00E5FF">/</span> DASHBOARD</div>
  <div class="hero-sub">Patient analytics, operational signals & exploratory data analysis</div>
</div>
""", unsafe_allow_html=True)

kpis = get_kpis(filtered)
kpi_cols = st.columns(4)
kpi_items = list(kpis.items())
for i, (label, value) in enumerate(kpi_items):
    if pd.isna(value):
        display = "—"
    elif label == "Insured patients":
        display = f"{value:.1f}%"
    elif isinstance(value, (int, np.integer)):
        display = f"{value:,}"
    else:
        display = f"{value:,.1f}"
    with kpi_cols[i % 4]:
        st.markdown(f'<div class="kpi"><div class="kpi-label">{label}</div><div class="kpi-value">{display}</div></div>',
                    unsafe_allow_html=True)
    if i == 3:
        kpi_cols = st.columns(3)

st.markdown("")
tab_overview, tab_demographics, tab_trends, tab_eda, tab_data = st.tabs([
    "⌂  Overview", "◎  Patient profile", "⌁  Trends & geography",
    "∿  Statistical EDA", "▤  Data quality"
])

with tab_overview:
    st.markdown('<div class="section-tag">01 / executive overview</div>', unsafe_allow_html=True)
    a, b = st.columns([1.05, 1])
    with a:
        st.plotly_chart(age_funnel(filtered), use_container_width=True, key="age_funnel")
    with b:
        st.plotly_chart(sunburst_chart(filtered), use_container_width=True, key="sunburst")
    st.markdown("#### Department snapshot")
    if "department" in filtered:
        st.plotly_chart(categorical_chart(filtered, "department"), use_container_width=True, key="dept_overview")

with tab_demographics:
    st.markdown('<div class="section-tag">02 / categorical exploration</div>', unsafe_allow_html=True)
    cat_cols = ["gender", "marital_status", "area", "city", "state", "blood_group",
                "symptoms", "current_condition", "allergies", "previous_surgery", "department"]
    available = [c for c in cat_cols if c in filtered.columns]
    chosen = st.multiselect("Choose categorical fields", available,
                            default=[c for c in ["gender", "marital_status", "blood_group", "department"] if c in available])
    for start in range(0, len(chosen), 2):
        cols = st.columns(2)
        for j, col in enumerate(chosen[start:start+2]):
            with cols[j]:
                st.plotly_chart(categorical_chart(filtered, col), use_container_width=True, key=f"cat_{col}")

with tab_trends:
    st.markdown('<div class="section-tag">03 / time & location intelligence</div>', unsafe_allow_html=True)
    left, right = st.columns(2)
    with left:
        st.plotly_chart(monthly_trend(filtered), use_container_width=True, key="monthly")
    with right:
        st.plotly_chart(daily_trend(filtered), use_container_width=True, key="daily")
    st.plotly_chart(state_choropleth(filtered), use_container_width=True, key="state_map")
    st.caption("The state map uses the GeoJSON source from the original notebook. If it cannot be reached, the dashboard falls back to a ranked state chart.")

with tab_eda:
    st.markdown('<div class="section-tag">04 / statistical laboratory</div>', unsafe_allow_html=True)
    st.markdown("### Distribution & outlier analysis")
    numeric = numeric_columns(filtered)
    if not numeric:
        st.warning("No numeric fields are available in the filtered dataset.")
    else:
        c1, c2 = st.columns([1, 1])
        with c1:
            feature = st.selectbox("Numeric feature", numeric, key="eda_feature")
        with c2:
            chart_type = st.selectbox("Distribution view", ["Histogram", "Box plot", "Violin plot"], key="eda_type")
        st.plotly_chart(distribution_chart(filtered, feature, chart_type), use_container_width=True, key="eda_distribution")
        st.markdown("#### IQR outlier report")
        st.caption("Outliers are flagged using the 1.5 × IQR rule. This is a screening signal, not proof of erroneous data.")
        outliers = outlier_summary(filtered)
        if not outliers.empty:
            st.dataframe(outliers, use_container_width=True, hide_index=True)
            row = outliers[outliers["Feature"] == feature]
            if not row.empty:
                r = row.iloc[0]
                st.info(f"{feature}: {int(r['Outliers'])} potential outliers ({r['Outlier %']:.2f}%). "
                        f"IQR fences: {r['Lower fence']:.2f} to {r['Upper fence']:.2f}.")
        st.markdown("#### Descriptive statistics")
        st.dataframe(descriptive_statistics(filtered), use_container_width=True, hide_index=True)

with tab_data:
    st.markdown('<div class="section-tag">05 / dataset health</div>', unsafe_allow_html=True)
    q1, q2, q3 = st.columns(3)
    q1.metric("Rows in current view", f"{len(filtered):,}")
    q2.metric("Duplicate rows", f"{duplicate_count(filtered):,}")
    q3.metric("Columns", f"{filtered.shape[1]:,}")
    st.markdown("#### Missing values & schema")
    quality = data_quality(filtered)
    st.dataframe(quality, use_container_width=True, hide_index=True)
    st.markdown("#### Connected doctor directory")
    st.caption("Directory fields only; authentication credentials are intentionally excluded.")
    safe_doctors = doctors_df.drop(columns=["password"], errors="ignore")
    st.dataframe(safe_doctors, use_container_width=True, hide_index=True)

st.markdown("---")
st.markdown('<div style="text-align:center;color:#607B98;font-size:11px;letter-spacing:1px;">DOCTOR NEON · HIMS ANALYTICS · AGGREGATED REPORTING</div>',
            unsafe_allow_html=True)
