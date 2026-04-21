"""Thin httpx client for calling the FastAPI backend from Streamlit pages."""

import os
from typing import Any

import httpx

BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
_TIMEOUT = 30.0


def _get(path: str, params: dict | None = None) -> Any:
    with httpx.Client(base_url=BASE_URL, timeout=_TIMEOUT) as client:
        resp = client.get(path, params=params or {})
        resp.raise_for_status()
        return resp.json()


def _post(path: str, json_body: dict) -> Any:
    with httpx.Client(base_url=BASE_URL, timeout=_TIMEOUT) as client:
        resp = client.post(path, json=json_body)
        resp.raise_for_status()
        return resp.json()


# ── Companies ─────────────────────────────────────────────────────────────────

def list_companies() -> list[dict]:
    return _get("/companies/")


def create_company(name: str, linkedin_url: str | None = None) -> dict:
    return _post("/companies/", {"name": name, "linkedin_url": linkedin_url})


def get_company(company_id: int) -> dict:
    return _get(f"/companies/{company_id}")


def get_employees(
    company_id: int,
    location: str | None = None,
    role_category: str | None = None,
    limit: int = 200,
) -> list[dict]:
    params: dict = {"limit": limit}
    if location:
        params["location"] = location
    if role_category:
        params["role_category"] = role_category
    return _get(f"/companies/{company_id}/employees", params=params)


def trigger_employee_scrape(
    company_id: int,
    location: str | None = None,
    title_filter: str | None = None,
    max_results: int = 300,
) -> dict:
    return _post(
        f"/companies/{company_id}/scrape-employees",
        {
            "company_id": company_id,
            "location": location,
            "title_filter": title_filter,
            "max_results": max_results,
        },
    )


def trigger_news_scrape(company_id: int) -> dict:
    return _post(f"/companies/{company_id}/scrape-news", {})


def get_news(company_id: int, limit: int = 20) -> list[dict]:
    return _get(f"/companies/{company_id}/news", params={"limit": limit})


def get_run_status(run_id: int) -> dict:
    return _get(f"/companies/runs/{run_id}")


# ── Jobs ──────────────────────────────────────────────────────────────────────

def trigger_job_scrape(
    keyword: str,
    company_id: int | None = None,
    location: str | None = None,
    date_posted: str = "past-month",
    max_results: int = 200,
) -> dict:
    return _post(
        "/jobs/scrape",
        {
            "keyword": keyword,
            "company_id": company_id,
            "location": location,
            "date_posted": date_posted,
            "max_results": max_results,
        },
    )


def get_hiring_trends(company_id: int | None = None, category: str | None = None) -> dict:
    params: dict = {}
    if company_id:
        params["company_id"] = company_id
    if category:
        params["category"] = category
    return _get("/jobs/trends", params=params)


# ── Evaluation ────────────────────────────────────────────────────────────────

def evaluate_profile(
    target_company_ids: list[int],
    linkedin_url: str | None = None,
    raw_profile_json: dict | None = None,
) -> dict:
    body: dict = {"target_company_ids": target_company_ids}
    if linkedin_url:
        body["linkedin_url"] = linkedin_url
    if raw_profile_json:
        body["raw_profile_json"] = raw_profile_json
    return _post("/evaluate/", body)
