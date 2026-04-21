"""Shared Pydantic request/response schemas for the API."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, HttpUrl


# ── Companies ────────────────────────────────────────────────────────────────

class CompanyCreate(BaseModel):
    name: str
    linkedin_url: str | None = None


class CompanyOut(BaseModel):
    id: int
    name: str
    linkedin_url: str | None
    industry: str | None
    hq_location: str | None
    last_employee_scrape: datetime | None
    last_news_scrape: datetime | None

    model_config = {"from_attributes": True}


class ScrapeEmployeesRequest(BaseModel):
    company_id: int
    location: str | None = None
    title_filter: str | None = None
    max_results: int = 300
    mode: str = "FULL"


class ScrapeRunOut(BaseModel):
    run_id: int
    status: str
    results_count: int | None
    cost_usd: float | None


# ── Employees ────────────────────────────────────────────────────────────────

class EmployeeOut(BaseModel):
    id: int
    name: str | None
    linkedin_url: str | None
    headline: str | None
    current_title: str | None
    llm_role_category: str | None
    last_title_before_current: str | None
    last_company_before_current: str | None
    top_school: str | None
    education_degree: str | None
    location: str | None
    full_profile_json: str | None
    scraped_at: datetime

    model_config = {"from_attributes": True}


# ── Jobs ─────────────────────────────────────────────────────────────────────

class ScrapeJobsRequest(BaseModel):
    keyword: str
    company_id: int | None = None
    location: str | None = None
    date_posted: str = "past-month"
    max_results: int = 200


class JobTrendPoint(BaseModel):
    month: str  # "2024-11"
    count: int
    category: str
    company_name: str | None


class JobTrendResponse(BaseModel):
    points: list[JobTrendPoint]


# ── Evaluation ───────────────────────────────────────────────────────────────

class EvaluationRequest(BaseModel):
    linkedin_url: str | None = None
    raw_profile_json: dict[str, Any] | None = None  # manual paste fallback
    target_company_ids: list[int]


class CompanyFitOut(BaseModel):
    company_name: str
    fit_score: int
    strengths: list[str]
    gaps: list[str]
    pitch_strategy: str
    stepping_stone: bool
    stepping_stone_rationale: str


class EvaluationResponse(BaseModel):
    companies: list[CompanyFitOut]
    top_recommendation: str
    suggested_stepping_stones: list[str]


# ── News ─────────────────────────────────────────────────────────────────────

class NewsArticleOut(BaseModel):
    id: int
    title: str | None
    url: str | None
    snippet: str | None
    published_date: str | None
    llm_signal: str | None

    model_config = {"from_attributes": True}
