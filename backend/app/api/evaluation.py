"""Profile evaluation endpoint — Feature 3."""

import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.schemas import (
    CompanyFitOut,
    EvaluationRequest,
    EvaluationResponse,
)
from backend.app.database import get_db
from backend.app.llm.profile_matcher import assess_fit
from backend.app.models.company import Company
from backend.app.models.employee import Employee
from backend.app.models.user_profile import UserProfile
from backend.app.scrapers.apify_client import run_actor
from backend.app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/evaluate", tags=["evaluation"])


@router.post("/", response_model=EvaluationResponse)
def evaluate_profile(payload: EvaluationRequest, db: Session = Depends(get_db)):
    # 1. Resolve user profile
    user_profile_json: dict = {}

    if payload.raw_profile_json:
        user_profile_json = payload.raw_profile_json
    elif payload.linkedin_url:
        user_profile_json = _fetch_linkedin_profile(payload.linkedin_url)
    else:
        raise HTTPException(status_code=422, detail="Provide either linkedin_url or raw_profile_json")

    # Persist / update user profile
    existing_user = db.query(UserProfile).order_by(UserProfile.id.desc()).first()
    if existing_user:
        existing_user.linkedin_url = payload.linkedin_url
        existing_user.raw_profile_json = json.dumps(user_profile_json)
        existing_user.name = user_profile_json.get("fullName")
        existing_user.current_title = (user_profile_json.get("positions") or [{}])[0].get("title")
    else:
        db.add(UserProfile(
            linkedin_url=payload.linkedin_url,
            raw_profile_json=json.dumps(user_profile_json),
            name=user_profile_json.get("fullName"),
            current_title=(user_profile_json.get("positions") or [{}])[0].get("title"),
        ))
    db.commit()

    # 2. Build company cohorts from DB employees
    company_cohorts = []
    for cid in payload.target_company_ids:
        company = db.get(Company, cid)
        if not company:
            continue
        employees = (
            db.query(Employee)
            .filter(Employee.company_id == cid)
            .limit(50)
            .all()
        )
        cohort_employees = [
            {
                "current_title": e.current_title,
                "last_title_before_current": e.last_title_before_current,
                "last_company_before_current": e.last_company_before_current,
                "top_school": e.top_school,
                "education_degree": e.education_degree,
            }
            for e in employees
        ]
        company_cohorts.append({"company_name": company.name, "employees": cohort_employees})

    if not company_cohorts:
        raise HTTPException(
            status_code=422,
            detail="No employee data found for the requested companies. Run employee scrapes first.",
        )

    # 3. LLM assessment
    result = assess_fit(user_profile_json, company_cohorts)

    return EvaluationResponse(
        companies=[
            CompanyFitOut(
                company_name=c.company_name,
                fit_score=c.fit_score,
                strengths=c.strengths,
                gaps=c.gaps,
                pitch_strategy=c.pitch_strategy,
                stepping_stone=c.stepping_stone,
                stepping_stone_rationale=c.stepping_stone_rationale,
            )
            for c in result.companies
        ],
        top_recommendation=result.top_recommendation,
        suggested_stepping_stones=result.suggested_stepping_stones,
    )


def _fetch_linkedin_profile(linkedin_url: str) -> dict:
    """Scrape the user's own LinkedIn profile via Apify."""
    items, _ = run_actor(
        settings.apify_profile_actor,
        {"profileUrls": [linkedin_url], "mode": "FULL"},
        timeout_secs=120,
    )
    if not items:
        raise HTTPException(status_code=404, detail="Could not fetch LinkedIn profile. Try pasting your profile JSON manually.")
    return items[0]
