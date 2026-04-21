"""Feature 1 — Company Intel: Employee profiles + news signals."""

import json

import streamlit as st

from ui.utils.api_client import (
    get_employees,
    get_news,
    list_companies,
    trigger_employee_scrape,
    trigger_news_scrape,
    get_run_status,
)
from backend.app.config import settings

st.set_page_config(page_title="Company Intel", layout="wide")
st.title("Company Intel")

# ── Company selector ──────────────────────────────────────────────────────────
companies = list_companies()
if not companies:
    st.warning("No companies tracked. Add one on the Home page first.")
    st.stop()

company_map = {c["name"]: c for c in companies}
selected_name = st.selectbox("Select company", list(company_map.keys()))
company = company_map[selected_name]

# ── Filters ───────────────────────────────────────────────────────────────────
col_loc, col_role, col_limit = st.columns([2, 2, 1])
with col_loc:
    location_filter = st.text_input("Filter by location", placeholder="e.g. San Francisco")
with col_role:
    role_options = ["(all)"] + list(settings.role_categories.keys())
    role_filter = st.selectbox("Filter by role category", role_options)
with col_limit:
    limit = st.number_input("Max rows", min_value=10, max_value=500, value=100, step=10)

# ── Trigger scrape ────────────────────────────────────────────────────────────
with st.expander("Trigger new scrape"):
    s_loc = st.text_input("Location filter for scrape", placeholder="e.g. New York")
    s_title = st.text_input("Title keyword filter for scrape", placeholder="e.g. engineer")
    s_max = st.slider("Max profiles", 50, 500, 200)
    if st.button("Start employee scrape"):
        run = trigger_employee_scrape(
            company["id"],
            location=s_loc or None,
            title_filter=s_title or None,
            max_results=s_max,
        )
        st.info(f"Run #{run['run_id']} queued — refresh the page in a few minutes to see results.")

# ── Employee table ────────────────────────────────────────────────────────────
st.divider()
st.subheader("Employees")

resolved_role = None if role_filter == "(all)" else role_filter
employees = get_employees(
    company["id"],
    location=location_filter or None,
    role_category=resolved_role,
    limit=int(limit),
)

if not employees:
    st.info("No employee data yet. Trigger a scrape above or use the sidebar on the Home page.")
else:
    st.caption(f"Showing {len(employees)} profiles")

    # Two-column table: Top School | Last Role Before Current | Name (linked)
    header_cols = st.columns([3, 3, 3, 2])
    header_cols[0].markdown("**Name**")
    header_cols[1].markdown("**Top School**")
    header_cols[2].markdown("**Last Role Before Current**")
    header_cols[3].markdown("**Location**")

    for emp in employees:
        row_cols = st.columns([3, 3, 3, 2])

        # Name with LinkedIn link
        name_label = emp.get("name") or "Unknown"
        li_url = emp.get("linkedin_url")
        if li_url:
            name_md = f"[{name_label}]({li_url})"
        else:
            name_md = name_label

        with row_cols[0]:
            st.markdown(name_md)
            # Hover preview via popover
            if emp.get("full_profile_json"):
                with st.popover("Preview"):
                    try:
                        profile = json.loads(emp["full_profile_json"])
                    except Exception:
                        profile = {}

                    st.markdown(f"**{profile.get('fullName') or name_label}**")
                    if profile.get("headline"):
                        st.caption(profile["headline"])
                    positions = profile.get("positions", [])
                    if positions:
                        st.markdown("**Experience**")
                        for pos in positions[:5]:
                            duration = f"{pos.get('startYear', '')}–{pos.get('endYear', 'present')}"
                            st.markdown(f"- {pos.get('title', '?')} @ {pos.get('companyName', '?')} _{duration}_")
                    educations = profile.get("educations", [])
                    if educations:
                        st.markdown("**Education**")
                        for edu in educations[:3]:
                            st.markdown(f"- {edu.get('degreeName', '')} {edu.get('schoolName', '')}".strip())

        row_cols[1].write(
            f"{emp.get('top_school') or '—'}" +
            (f"\n_{emp.get('education_degree')}_" if emp.get("education_degree") else "")
        )
        last_role = emp.get("last_title_before_current")
        last_co = emp.get("last_company_before_current")
        if last_role:
            row_cols[2].write(f"{last_role}" + (f" @ {last_co}" if last_co else ""))
        else:
            row_cols[2].write("—")
        row_cols[3].write(emp.get("location") or "—")

# ── News signals ──────────────────────────────────────────────────────────────
st.divider()
col_news, col_refresh = st.columns([8, 1])
col_news.subheader("Recent News Signals")
if col_refresh.button("Refresh news"):
    trigger_news_scrape(company["id"])
    st.info("News scrape queued.")

news_articles = get_news(company["id"], limit=10)
if not news_articles:
    st.info("No news yet. Trigger a news scrape.")
else:
    for article in news_articles:
        with st.container():
            signal = article.get("llm_signal")
            if signal:
                st.success(f"**Signal:** {signal}")
            title = article.get("title") or "Untitled"
            url = article.get("url")
            pub = article.get("published_date") or ""
            if url:
                st.markdown(f"[{title}]({url})  _({pub})_")
            else:
                st.markdown(f"**{title}**  _({pub})_")
            if article.get("snippet"):
                st.caption(article["snippet"][:200])
            st.divider()
