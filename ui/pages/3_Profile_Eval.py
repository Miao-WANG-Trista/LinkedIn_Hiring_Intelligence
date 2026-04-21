"""Feature 3 — Profile Evaluation: fit score vs hired cohorts."""

import json

import streamlit as st

from ui.utils.api_client import evaluate_profile, list_companies

st.set_page_config(page_title="Profile Evaluation", layout="wide")
st.title("Profile Evaluation")
st.caption("Compare your background against who these companies actually hired, and get an honest fit score + pitch strategy.")

companies = list_companies()
if not companies:
    st.warning("No companies tracked. Add one on the Home page first.")
    st.stop()

# ── Profile input ─────────────────────────────────────────────────────────────
st.subheader("Your Profile")
input_method = st.radio("Input method", ["LinkedIn URL (auto-fetch)", "Paste profile JSON manually"])

linkedin_url = None
raw_profile_json = None

if input_method == "LinkedIn URL (auto-fetch)":
    linkedin_url = st.text_input(
        "Your LinkedIn profile URL",
        placeholder="https://www.linkedin.com/in/your-handle/",
    )
    st.caption(
        "This will use Apify to fetch your public profile. "
        "Make sure your profile is public or use the JSON paste option."
    )
else:
    st.caption(
        "Export your LinkedIn profile data as JSON (from Developer Tools or a prior Apify run) "
        "and paste it below."
    )
    raw_json_str = st.text_area("Profile JSON", height=200, placeholder='{"fullName": "...", "positions": [...], ...}')
    if raw_json_str:
        try:
            raw_profile_json = json.loads(raw_json_str)
        except json.JSONDecodeError as e:
            st.error(f"Invalid JSON: {e}")

# ── Target companies ──────────────────────────────────────────────────────────
st.subheader("Target Companies")
company_options = {c["name"]: c["id"] for c in companies}
selected_companies = st.multiselect(
    "Select companies to evaluate against",
    options=list(company_options.keys()),
    default=list(company_options.keys())[:3],
)
selected_ids = [company_options[name] for name in selected_companies]

# ── Run evaluation ────────────────────────────────────────────────────────────
if st.button("Evaluate my fit", type="primary"):
    if not linkedin_url and not raw_profile_json:
        st.error("Provide your LinkedIn URL or paste your profile JSON.")
        st.stop()
    if not selected_ids:
        st.error("Select at least one target company.")
        st.stop()

    with st.spinner("Fetching data and running AI analysis — this may take 20–60 seconds..."):
        try:
            result = evaluate_profile(
                target_company_ids=selected_ids,
                linkedin_url=linkedin_url or None,
                raw_profile_json=raw_profile_json,
            )
        except Exception as e:
            st.error(f"Evaluation failed: {e}")
            st.stop()

    # ── Results ───────────────────────────────────────────────────────────────
    st.divider()
    st.subheader("Results")

    top_rec = result.get("top_recommendation")
    if top_rec:
        st.info(f"**Top recommendation:** {top_rec}")

    stepping_stones = result.get("suggested_stepping_stones", [])
    if stepping_stones:
        st.warning(f"**Suggested stepping stones:** {', '.join(stepping_stones)}")

    companies_results = sorted(result.get("companies", []), key=lambda x: x["fit_score"], reverse=True)

    for company_fit in companies_results:
        score = company_fit["fit_score"]
        color = "green" if score >= 7 else "orange" if score >= 5 else "red"

        with st.expander(
            f"{company_fit['company_name']} — Fit Score: {score}/10 {'✓' if score >= 7 else '~' if score >= 5 else '✗'}",
            expanded=score >= 6,
        ):
            col_str, col_gap = st.columns(2)

            with col_str:
                st.markdown("**Strengths**")
                for s in company_fit.get("strengths", []):
                    st.markdown(f"- {s}")

            with col_gap:
                st.markdown("**Gaps**")
                for g in company_fit.get("gaps", []):
                    st.markdown(f"- {g}")

            st.markdown("**How to pitch yourself**")
            st.markdown(company_fit.get("pitch_strategy", "—"))

            if company_fit.get("stepping_stone"):
                st.caption(f"Consider as stepping stone: {company_fit.get('stepping_stone_rationale', '')}")
