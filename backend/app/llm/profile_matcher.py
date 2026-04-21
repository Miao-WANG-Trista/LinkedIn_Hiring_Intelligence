"""Feature 3: Evaluate a user's profile against a cohort of hired employees.

Returns a structured fit assessment per target company.
"""

import json
import logging
from typing import Any

from pydantic import BaseModel

from backend.app.config import settings
from backend.app.llm.openai_client import chat_structured

logger = logging.getLogger(__name__)

_SYSTEM = (
    "You are a senior recruiter with deep expertise in AI/ML companies. "
    "Given a candidate's profile and a sample of people a company has actually hired, "
    "assess the candidate's fit. Be honest, specific, and actionable. "
    "Focus on patterns in the hired cohort that the candidate matches or misses."
)


class CompanyFitResult(BaseModel):
    company_name: str
    fit_score: int  # 1-10
    strengths: list[str]  # 2-4 bullet points
    gaps: list[str]  # 2-4 bullet points
    pitch_strategy: str  # One paragraph: how to frame yourself for this company
    stepping_stone: bool  # True if this company is better as a stepping stone than a direct target
    stepping_stone_rationale: str  # Only meaningful if stepping_stone=True


class FitAssessmentResult(BaseModel):
    companies: list[CompanyFitResult]
    top_recommendation: str  # Which company to target first and why
    suggested_stepping_stones: list[str]  # Company names to build towards the target


def _summarize_employee(emp: dict[str, Any]) -> str:
    parts = []
    if emp.get("current_title"):
        parts.append(f"Title: {emp['current_title']}")
    if emp.get("last_title_before_current"):
        parts.append(f"Previous: {emp['last_title_before_current']} @ {emp.get('last_company_before_current', '?')}")
    if emp.get("top_school"):
        parts.append(f"Education: {emp.get('education_degree', '')} {emp['top_school']}".strip())
    return " | ".join(parts)


def _summarize_user(profile_json: dict[str, Any]) -> str:
    """Extract a compact text summary from a raw Apify profile dict."""
    parts = []
    if profile_json.get("fullName"):
        parts.append(f"Name: {profile_json['fullName']}")
    if profile_json.get("headline"):
        parts.append(f"Headline: {profile_json['headline']}")
    positions = profile_json.get("positions", [])
    for i, pos in enumerate(positions[:4]):
        label = "Current" if i == 0 else f"Previous {i}"
        parts.append(f"{label}: {pos.get('title', '?')} @ {pos.get('companyName', '?')}")
    educations = profile_json.get("educations", [])
    for edu in educations[:2]:
        parts.append(f"Education: {edu.get('degreeName', '')} {edu.get('schoolName', '')}".strip())
    skills = profile_json.get("skills", [])
    if skills:
        parts.append(f"Skills: {', '.join(s.get('name', s) if isinstance(s, dict) else str(s) for s in skills[:10])}")
    return "\n".join(parts)


def assess_fit(
    user_profile_json: dict[str, Any],
    company_cohorts: list[dict[str, Any]],
) -> FitAssessmentResult:
    """Assess how well a user fits each target company.

    Args:
        user_profile_json: Raw Apify profile dict for the user.
        company_cohorts: List of dicts with keys:
            - company_name: str
            - employees: list of employee dicts (from DB, max 30-50 per company)

    Returns:
        FitAssessmentResult with per-company scores and overall recommendation.
    """
    user_summary = _summarize_user(user_profile_json)

    company_blocks = []
    for cohort in company_cohorts:
        name = cohort["company_name"]
        emp_summaries = [_summarize_employee(e) for e in cohort["employees"][:40]]
        block = f"=== {name} ===\nHired employees sample:\n" + "\n".join(
            f"  - {s}" for s in emp_summaries
        )
        company_blocks.append(block)

    prompt = (
        f"Candidate profile:\n{user_summary}\n\n"
        f"Target companies and their hired employees:\n"
        + "\n\n".join(company_blocks)
        + "\n\nAssess the candidate's fit for each company."
    )

    result = chat_structured(
        messages=[{"role": "user", "content": prompt}],
        response_model=FitAssessmentResult,
        model=settings.openai_analysis_model,
        max_tokens=2000,
        system_prompt=_SYSTEM,
    )
    return result
