"""Company and employee endpoints."""

import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.schemas import (
    CompanyCreate,
    CompanyOut,
    EmployeeOut,
    NewsArticleOut,
    ScrapeEmployeesRequest,
    ScrapeRunOut,
)
from backend.app.database import get_db
from backend.app.models.company import Company
from backend.app.models.employee import Employee
from backend.app.models.news_article import NewsArticle
from backend.app.models.user_profile import ScrapeRun
from backend.app.scrapers.company_employees import scrape_employees
from backend.app.scrapers.news_scraper import fetch_company_news
from backend.app.llm.news_analyzer import analyze_articles_batch
from backend.app.llm.role_classifier import classify_title

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("/", response_model=list[CompanyOut])
def list_companies(db: Session = Depends(get_db)):
    return db.query(Company).order_by(Company.name).all()


@router.post("/", response_model=CompanyOut, status_code=201)
def create_company(payload: CompanyCreate, db: Session = Depends(get_db)):
    existing = db.query(Company).filter(Company.name == payload.name).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Company '{payload.name}' already tracked.")
    company = Company(name=payload.name, linkedin_url=payload.linkedin_url)
    db.add(company)
    db.commit()
    db.refresh(company)
    return company


@router.get("/{company_id}", response_model=CompanyOut)
def get_company(company_id: int, db: Session = Depends(get_db)):
    company = db.get(Company, company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    return company


@router.get("/{company_id}/employees", response_model=list[EmployeeOut])
def get_employees(
    company_id: int,
    location: str | None = None,
    role_category: str | None = None,
    limit: int = 200,
    db: Session = Depends(get_db),
):
    q = db.query(Employee).filter(Employee.company_id == company_id)
    if location:
        q = q.filter(Employee.location.ilike(f"%{location}%"))
    if role_category:
        q = q.filter(Employee.llm_role_category == role_category)
    return q.order_by(Employee.scraped_at.desc()).limit(limit).all()


@router.post("/{company_id}/scrape-employees", response_model=ScrapeRunOut, status_code=202)
def trigger_employee_scrape(
    company_id: int,
    payload: ScrapeEmployeesRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    company = db.get(Company, company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    if not company.linkedin_url:
        raise HTTPException(status_code=422, detail="Company has no LinkedIn URL set.")

    run = ScrapeRun(
        actor_id="harvestapi/linkedin-company-employees",
        company_id=company_id,
        status="pending",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    background_tasks.add_task(
        _run_employee_scrape,
        run_id=run.id,
        company_id=company_id,
        linkedin_url=company.linkedin_url,
        location=payload.location,
        title_filter=payload.title_filter,
        max_results=payload.max_results,
        mode=payload.mode,
    )

    return ScrapeRunOut(run_id=run.id, status="pending", results_count=None, cost_usd=None)


@router.post("/{company_id}/scrape-news", response_model=ScrapeRunOut, status_code=202)
def trigger_news_scrape(
    company_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    company = db.get(Company, company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")

    run = ScrapeRun(
        actor_id="bing-news",
        company_id=company_id,
        status="pending",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    background_tasks.add_task(_run_news_scrape, run_id=run.id, company_id=company_id, company_name=company.name)

    return ScrapeRunOut(run_id=run.id, status="pending", results_count=None, cost_usd=None)


@router.get("/{company_id}/news", response_model=list[NewsArticleOut])
def get_news(company_id: int, limit: int = 20, db: Session = Depends(get_db)):
    return (
        db.query(NewsArticle)
        .filter(NewsArticle.company_id == company_id)
        .order_by(NewsArticle.published_date.desc())
        .limit(limit)
        .all()
    )


@router.get("/runs/{run_id}", response_model=ScrapeRunOut)
def get_run_status(run_id: int, db: Session = Depends(get_db)):
    run = db.get(ScrapeRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return ScrapeRunOut(
        run_id=run.id,
        status=run.status,
        results_count=run.results_count,
        cost_usd=run.cost_usd,
    )


# ── Background tasks ─────────────────────────────────────────────────────────

def _run_employee_scrape(
    run_id: int,
    company_id: int,
    linkedin_url: str,
    location: str | None,
    title_filter: str | None,
    max_results: int,
    mode: str,
):
    from backend.app.database import SessionLocal

    db = SessionLocal()
    run = db.get(ScrapeRun, run_id)
    run.status = "running"
    db.commit()

    try:
        employees_data, cost_usd = scrape_employees(
            company_linkedin_url=linkedin_url,
            location=location,
            title_filter=title_filter,
            max_results=max_results,
            mode=mode,
        )

        saved = 0
        for emp_data in employees_data:
            # Upsert by linkedin_url
            existing = None
            if emp_data.linkedin_url:
                existing = db.query(Employee).filter(Employee.linkedin_url == emp_data.linkedin_url).first()

            # LLM classify current title
            categories = classify_title(emp_data.current_title or "", "")
            llm_category = categories[0] if categories else None

            if existing:
                existing.name = emp_data.name
                existing.headline = emp_data.headline
                existing.current_title = emp_data.current_title
                existing.llm_role_category = llm_category
                existing.last_title_before_current = emp_data.last_title_before_current
                existing.last_company_before_current = emp_data.last_company_before_current
                existing.top_school = emp_data.top_school
                existing.education_degree = emp_data.education_degree
                existing.location = emp_data.location
                existing.full_profile_json = emp_data.full_profile_json
                existing.scraped_at = datetime.now(timezone.utc)
            else:
                db.add(Employee(
                    company_id=company_id,
                    name=emp_data.name,
                    linkedin_url=emp_data.linkedin_url,
                    headline=emp_data.headline,
                    current_title=emp_data.current_title,
                    llm_role_category=llm_category,
                    last_title_before_current=emp_data.last_title_before_current,
                    last_company_before_current=emp_data.last_company_before_current,
                    top_school=emp_data.top_school,
                    education_degree=emp_data.education_degree,
                    location=emp_data.location,
                    full_profile_json=emp_data.full_profile_json,
                ))
            saved += 1

        company = db.get(Company, company_id)
        company.last_employee_scrape = datetime.now(timezone.utc)
        run.status = "succeeded"
        run.results_count = saved
        run.cost_usd = cost_usd
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
        logger.info("Employee scrape done: %d profiles, $%.4f", saved, cost_usd)

    except Exception:
        logger.exception("Employee scrape failed for company %d", company_id)
        run.status = "failed"
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()


def _run_news_scrape(run_id: int, company_id: int, company_name: str):
    from backend.app.database import SessionLocal

    db = SessionLocal()
    run = db.get(ScrapeRun, run_id)
    run.status = "running"
    db.commit()

    try:
        articles = fetch_company_news(company_name, days_back=90)
        signals = analyze_articles_batch(company_name, articles)

        saved = 0
        for article, signal in zip(articles, signals):
            if not article.url:
                continue
            existing = db.query(NewsArticle).filter(NewsArticle.url == article.url).first()
            if existing:
                existing.llm_signal = signal
            else:
                db.add(NewsArticle(
                    company_id=company_id,
                    title=article.title,
                    url=article.url,
                    snippet=article.snippet,
                    published_date=article.published_date,
                    llm_signal=signal,
                ))
                saved += 1

        company = db.get(Company, company_id)
        company.last_news_scrape = datetime.now(timezone.utc)
        run.status = "succeeded"
        run.results_count = saved
        run.cost_usd = 0.0
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
        logger.info("News scrape done: %d new articles for %s", saved, company_name)

    except Exception:
        logger.exception("News scrape failed for company %d", company_id)
        run.status = "failed"
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()
