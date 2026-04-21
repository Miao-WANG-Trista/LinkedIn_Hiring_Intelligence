"""LinkedIn Insights — Home page & company management sidebar."""

import streamlit as st

from ui.utils.api_client import (
    create_company,
    list_companies,
    trigger_employee_scrape,
    trigger_news_scrape,
)

st.set_page_config(
    page_title="LinkedIn Insights",
    page_icon="🔍",
    layout="wide",
)

st.title("LinkedIn Insights")
st.caption("AI/ML job market intelligence powered by Apify + OpenAI")

# ── Sidebar: tracked companies ────────────────────────────────────────────────
with st.sidebar:
    st.header("Tracked Companies")

    try:
        companies = list_companies()
    except Exception as e:
        st.error(f"Cannot reach API: {e}")
        companies = []

    if companies:
        for c in companies:
            with st.expander(c["name"], expanded=False):
                st.caption(f"LinkedIn: {c.get('linkedin_url') or 'not set'}")
                cols = st.columns(2)
                with cols[0]:
                    if st.button("Scrape employees", key=f"emp_{c['id']}"):
                        with st.spinner("Queuing..."):
                            run = trigger_employee_scrape(c["id"])
                        st.success(f"Run #{run['run_id']} queued")
                with cols[1]:
                    if st.button("Scrape news", key=f"news_{c['id']}"):
                        with st.spinner("Queuing..."):
                            run = trigger_news_scrape(c["id"])
                        st.success(f"Run #{run['run_id']} queued")
    else:
        st.info("No companies tracked yet. Add one below.")

    st.divider()
    st.subheader("Add Company")
    with st.form("add_company_form", clear_on_submit=True):
        new_name = st.text_input("Company name", placeholder="e.g. Mistral AI")
        new_url = st.text_input(
            "LinkedIn URL (optional)",
            placeholder="https://www.linkedin.com/company/mistralai/",
        )
        submitted = st.form_submit_button("Track")
        if submitted and new_name:
            try:
                company = create_company(new_name, new_url or None)
                st.success(f"Added: {company['name']}")
                st.rerun()
            except Exception as e:
                st.error(str(e))

# ── Main area ─────────────────────────────────────────────────────────────────
st.markdown(
    """
### How to use this tool

| Page | What it does |
|---|---|
| **Company Intel** | Browse employees by company, filter by location or role, see who they hired and from where |
| **Hiring Trends** | See how hiring volume changes month-over-month for specific role categories |
| **Profile Eval** | Compare your background against who companies actually hired and get a fit score + pitch strategy |

**Getting started:**
1. Your seed companies (Mistral AI, Cohere, OpenAI) are pre-loaded.
2. For each company, click **Scrape employees** to pull fresh profiles.
3. Navigate to the pages above to explore the data.
"""
)
