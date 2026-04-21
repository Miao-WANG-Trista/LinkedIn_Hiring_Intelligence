"""Job postings and hiring trend endpoints."""

import json
import logging
from collections import defaultdict
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.schemas import (
    JobTrendPoint,
    JobTrendResponse,
    ScrapeJobsRequest,
    ScrapeRunOut,
)
from backend.app.database import get_db
from backend.app.models.company import Company
from backend.app.models.job_posting import JobPosting
from backend.app.models.user_profile import ScrapeRun
from backend.app.scrapers.job_scraper import scrape_jobs
from backend.app.llm.role_classifier import classify_title

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/scrape", response_model=ScrapeRunOut, status_code=202)
def trigger_job_scrape(
    payload: ScrapeJobsRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    company = None
    if payload.company_id:
        company = db.get(Company, payload.company_id)
        if not company:
            raise HTTPException(status_code=404, detail="Company not found")

    run = ScrapeRun(
        actor_id="curious_coder/linkedin-jobs-scraper",
        company_id=payload.company_id,
        status="pending",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    background_tasks.add_task(
        _run_job_scrape,
        run_id=run.id,
        keyword=payload.keyword,
        company_id=payload.company_id,
        company_name=company.name if company else None,
        location=payload.location,
        date_posted=payload.date_posted,
        max_results=payload.max_results,
    )
    return ScrapeRunOut(run_id=run.id, status="pending", results_count=None, cost_usd=None)


@router.get("/trends", response_model=JobTrendResponse)
def get_hiring_trends(
    company_id: int | None = None,
    category: str | None = None,
    db: Session = Depends(get_db),
):
    """Return monthly job counts grouped by (category, company_name)."""
    q = db.query(JobPosting)
    if company_id:
        q = q.filter(JobPosting.company_id == company_id)

    postings = q.all()
    counts: dict[tuple[str, str, str], int] = defaultdict(int)

    for posting in postings:
        if not posting.posted_date:
            continue
        month = posting.posted_date[:7]  # "YYYY-MM"
        categories = json.loads(posting.keywords_matched) if posting.keywords_matched else ["uncategorized"]
        company_name = posting.company.name if posting.company else "Unknown"

        for cat in categories:
            if category and cat != category:
                continue
            counts[(month, cat, company_name)] += 1

    points = [
        JobTrendPoint(month=month, count=count, category=cat, company_name=cname)
        for (month, cat, cname), count in sorted(counts.items())
    ]
    return JobTrendResponse(points=points)


# ── Background task ───────────────────────────────────────────────────────────

def _run_job_scrape(
    run_id: int,
    keyword: str,
    company_id: int | None,
    company_name: str | None,
    location: str | None,
    date_posted: str,
    max_results: int,
):
    from backend.app.database import SessionLocal

    db = SessionLocal()
    run = db.get(ScrapeRun, run_id)
    run.status = "running"
    db.commit()

    try:
        jobs_data, cost_usd = scrape_jobs(
            keyword=keyword,
            location=location,
            company_name=company_name,
            date_posted=date_posted,
            max_results=max_results,
        )

        # Resolve company_id by name if not passed
        def _resolve_company_id(name: str | None) -> int | None:
            if not name:
                return company_id
            c = db.query(Company).filter(Company.name.ilike(f"%{name}%")).first()
            return c.id if c else company_id

        saved = 0
        for job in jobs_data:
            if job.apify_job_id:
                existing = db.query(JobPosting).filter(
                    JobPosting.apify_job_id == job.apify_job_id
                ).first()
                if existing:
                    continue  # already stored

            categories = classify_title(job.title or "", job.description or "")
            resolved_company_id = _resolve_company_id(job.company_name)

            db.add(JobPosting(
                company_id=resolved_company_id,
                title=job.title,
                location=job.location,
                seniority=job.seniority,
                employment_type=job.employment_type,
                posted_date=job.posted_date,
                keywords_matched=json.dumps(categories),
                apify_job_id=job.apify_job_id,
                raw_json=job.raw_json,
            ))
            saved += 1

        if company_id:
            company = db.get(Company, company_id)
            if company:
                company.last_job_scrape = datetime.now(timezone.utc)

        run.status = "succeeded"
        run.results_count = saved
        run.cost_usd = cost_usd
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
        logger.info("Job scrape done: %d new postings, $%.4f", saved, cost_usd)

    except Exception:
        logger.exception("Job scrape failed (keyword=%s, company=%s)", keyword, company_name)
        run.status = "failed"
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()
