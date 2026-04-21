"""Scrape employees for a company using harvestapi/linkedin-company-employees.

Returns structured EmployeeData objects ready for DB insertion.
"""

import json
from dataclasses import dataclass, field

from backend.app.config import settings
from backend.app.scrapers.apify_client import run_actor


@dataclass
class EmployeeData:
    name: str | None
    linkedin_url: str | None
    headline: str | None
    current_title: str | None
    last_title_before_current: str | None
    last_company_before_current: str | None
    top_school: str | None
    education_degree: str | None
    location: str | None
    full_profile_json: str


def _extract_last_role(positions: list[dict]) -> tuple[str | None, str | None]:
    """Return (title, company) of the role immediately before the current one."""
    if len(positions) < 2:
        return None, None
    # Apify returns positions sorted newest-first
    prev = positions[1]
    return prev.get("title"), prev.get("companyName")


def _extract_top_school(education: list[dict]) -> tuple[str | None, str | None]:
    """Return (school_name, degree) of the highest / most notable education entry."""
    if not education:
        return None, None
    # Take first entry (Apify returns newest first; for most people that's grad school)
    entry = education[0]
    school = entry.get("schoolName") or entry.get("school")
    degree = entry.get("degreeName") or entry.get("degree")
    return school, degree


def scrape_employees(
    company_linkedin_url: str,
    location: str | None = None,
    title_filter: str | None = None,
    max_results: int = 500,
    mode: str = "FULL",
) -> tuple[list[EmployeeData], float]:
    """Fetch employees from a LinkedIn company page.

    Args:
        company_linkedin_url: Full LinkedIn company URL.
        location: Free-text location filter (e.g. "San Francisco Bay Area").
        title_filter: Fuzzy title filter (e.g. "engineer").
        max_results: Maximum number of profiles to retrieve.
        mode: "SHORT", "FULL", or "FULL_WITH_EMAIL".

    Returns:
        (list of EmployeeData, estimated_cost_usd)
    """
    run_input: dict = {
        "companyUrl": company_linkedin_url,
        "count": max_results,
        "mode": mode,
    }
    if location:
        run_input["location"] = location
    if title_filter:
        run_input["searchQuery"] = title_filter

    raw_items, cost_usd = run_actor(
        settings.apify_employee_actor,
        run_input,
        timeout_secs=600,
    )

    employees: list[EmployeeData] = []
    for item in raw_items:
        positions = item.get("positions", []) or []
        education = item.get("educations", []) or []

        current_title = None
        if positions:
            current_title = positions[0].get("title")

        last_title, last_company = _extract_last_role(positions)
        top_school, edu_degree = _extract_top_school(education)

        employees.append(
            EmployeeData(
                name=item.get("fullName") or item.get("name"),
                linkedin_url=item.get("linkedInUrl") or item.get("profileUrl"),
                headline=item.get("headline"),
                current_title=current_title,
                last_title_before_current=last_title,
                last_company_before_current=last_company,
                top_school=top_school,
                education_degree=edu_degree,
                location=item.get("location"),
                full_profile_json=json.dumps(item),
            )
        )

    return employees, cost_usd
