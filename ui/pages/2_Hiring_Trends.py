"""Feature 2 — Hiring Trends: monthly job count chart by role category."""

import pandas as pd
import plotly.express as px
import streamlit as st

from ui.utils.api_client import (
    get_hiring_trends,
    list_companies,
    trigger_job_scrape,
)
from backend.app.config import settings

st.set_page_config(page_title="Hiring Trends", layout="wide")
st.title("Hiring Trends")

companies = list_companies()
company_map = {c["name"]: c for c in companies}
company_names_all = ["(all companies)"] + list(company_map.keys())

# ── Filters ───────────────────────────────────────────────────────────────────
col1, col2 = st.columns(2)
with col1:
    selected_company = st.selectbox("Company", company_names_all)
with col2:
    role_options = ["(all categories)"] + list(settings.role_categories.keys())
    selected_category = st.selectbox("Role category", role_options)

# ── Trigger new job scrape ────────────────────────────────────────────────────
with st.expander("Scrape new job postings"):
    kw_options = list(settings.role_categories.keys()) + ["custom"]
    kw_choice = st.selectbox("Keyword / category", kw_options)
    custom_kw = ""
    if kw_choice == "custom":
        custom_kw = st.text_input("Custom keyword", placeholder="e.g. Forward Deployed Engineer")
    keyword = custom_kw if kw_choice == "custom" else kw_choice.replace("_", " ")

    scrape_company = st.selectbox("Company (optional)", ["(all)"] + list(company_map.keys()), key="scrape_co")
    scrape_location = st.text_input("Location (optional)", placeholder="e.g. United States")
    scrape_date = st.selectbox("Date range", ["past-month", "past-week", "past-day"])
    scrape_max = st.slider("Max results", 50, 500, 200)

    if st.button("Start job scrape"):
        cid = company_map[scrape_company]["id"] if scrape_company != "(all)" else None
        run = trigger_job_scrape(
            keyword=keyword,
            company_id=cid,
            location=scrape_location or None,
            date_posted=scrape_date,
            max_results=scrape_max,
        )
        st.info(f"Run #{run['run_id']} queued — refresh chart in a few minutes.")

# ── Chart ─────────────────────────────────────────────────────────────────────
st.divider()
cid = company_map[selected_company]["id"] if selected_company != "(all companies)" else None
cat = None if selected_category == "(all categories)" else selected_category

data = get_hiring_trends(company_id=cid, category=cat)
points = data.get("points", [])

if not points:
    st.info("No data yet. Trigger a job scrape above to start collecting trend data.")
else:
    df = pd.DataFrame(points)
    df["month"] = pd.to_datetime(df["month"], format="%Y-%m")

    fig = px.line(
        df,
        x="month",
        y="count",
        color="category",
        line_dash="company_name",
        markers=True,
        title="Hiring Volume Over Time",
        labels={"month": "Month", "count": "Job Postings", "category": "Role Category", "company_name": "Company"},
    )
    fig.update_layout(xaxis_tickformat="%b %Y", legend_title="Category / Company")
    st.plotly_chart(fig, use_container_width=True)

    # Summary table
    st.subheader("Summary table")
    summary = df.groupby(["category", "company_name"])["count"].sum().reset_index()
    summary.columns = ["Role Category", "Company", "Total Postings"]
    st.dataframe(summary.sort_values("Total Postings", ascending=False), use_container_width=True)
