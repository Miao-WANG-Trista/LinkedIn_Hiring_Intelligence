"""Scrape job postings using curious_coder/linkedin-jobs-scraper."""

import json
from dataclasses import dataclass
from urllib.parse import quote_plus

from backend.app.config import settings
from backend.app.scrapers.apify_client import run_actor


@dataclass
class JobData:
    apify_job_id: str | None
    title: str | None
    company_name: str | None
    location: str | None
    seniority: str | None
    employment_type: str | None
    posted_date: str | None  # ISO date string e.g. "2024-11-15"
    description: str | None
    raw_json: str


def _build_linkedin_jobs_url(
    keyword: str,
    location: str | None = None,
    company_name: str | None = None,
    date_posted: str = "past-month",
) -> str:
    """Construct a LinkedIn public jobs search URL for the actor input."""
    base = "https://www.linkedin.com/jobs/search/?"
    params = [f"keywords={quote_plus(keyword)}"]
    if location:
        params.append(f"location={quote_plus(location)}")
    if company_name:
        params.append(f"f_C={quote_plus(company_name)}")
    # date posted filter: r86400=24h, r604800=week, r2592000=month
    date_map = {"past-day": "r86400", "past-week": "r604800", "past-month": "r2592000"}
    params.append(f"f_TPR={date_map.get(date_posted, 'r2592000')}")
    return base + "&".join(params)


def scrape_jobs(
    keyword: str,
    location: str | None = None,
    company_name: str | None = None,
    date_posted: str = "past-month",
    max_results: int = 200,
) -> tuple[list[JobData], float]:
    """Fetch job postings from LinkedIn public search.

    Returns:
        (list of JobData, estimated_cost_usd)
    """
    search_url = _build_linkedin_jobs_url(keyword, location, company_name, date_posted)

    run_input = {
        "startUrls": [{"url": search_url}],
        "count": max_results,
    }

    raw_items, cost_usd = run_actor(
        settings.apify_jobs_actor,
        run_input,
        timeout_secs=300,
    )

    jobs: list[JobData] = []
    for item in raw_items:
        # Normalize posted date: Apify returns strings like "2024-11-15T00:00:00.000Z" or just "2024-11-15"
        raw_date = item.get("postedAt") or item.get("postedDate") or item.get("listingDate")
        if raw_date and "T" in str(raw_date):
            posted_date = str(raw_date).split("T")[0]
        else:
            posted_date = str(raw_date) if raw_date else None

        jobs.append(
            JobData(
                apify_job_id=str(item.get("id") or item.get("jobId") or ""),
                title=item.get("title"),
                company_name=item.get("companyName") or item.get("company"),
                location=item.get("location"),
                seniority=item.get("seniorityLevel"),
                employment_type=item.get("employmentType"),
                posted_date=posted_date,
                description=item.get("descriptionText") or item.get("description"),
                raw_json=json.dumps(item),
            )
        )

    return jobs, cost_usd
