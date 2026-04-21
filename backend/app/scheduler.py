"""APScheduler setup for periodic data refresh.

Daily:  Re-scrape Bing News for all tracked companies + re-run LLM signal extraction.
Weekly: Re-scrape employee profiles for all tracked companies.
"""

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ThreadPoolExecutor

from backend.app.config import settings

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def get_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is None:
        jobstores = {
            "default": SQLAlchemyJobStore(url=settings.database_url)
        }
        executors = {"default": ThreadPoolExecutor(max_workers=2)}
        _scheduler = BackgroundScheduler(
            jobstores=jobstores,
            executors=executors,
            timezone=settings.scheduler_timezone,
        )
    return _scheduler


def _daily_news_refresh():
    from backend.app.database import SessionLocal
    from backend.app.models.company import Company
    from backend.app.api.companies import _run_news_scrape
    from backend.app.models.user_profile import ScrapeRun

    db = SessionLocal()
    try:
        companies = db.query(Company).all()
        for company in companies:
            run = ScrapeRun(actor_id="bing-news", company_id=company.id, status="pending")
            db.add(run)
            db.commit()
            db.refresh(run)
            logger.info("Scheduled news refresh for %s (run %d)", company.name, run.id)
            _run_news_scrape(run.id, company.id, company.name)
    finally:
        db.close()


def _weekly_employee_refresh():
    from backend.app.database import SessionLocal
    from backend.app.models.company import Company
    from backend.app.api.companies import _run_employee_scrape
    from backend.app.models.user_profile import ScrapeRun

    db = SessionLocal()
    try:
        companies = db.query(Company).filter(Company.linkedin_url.isnot(None)).all()
        for company in companies:
            run = ScrapeRun(
                actor_id="harvestapi/linkedin-company-employees",
                company_id=company.id,
                status="pending",
            )
            db.add(run)
            db.commit()
            db.refresh(run)
            logger.info("Scheduled employee refresh for %s (run %d)", company.name, run.id)
            _run_employee_scrape(
                run_id=run.id,
                company_id=company.id,
                linkedin_url=company.linkedin_url,
                location=None,
                title_filter=None,
                max_results=300,
                mode="FULL",
            )
    finally:
        db.close()


def start_scheduler():
    scheduler = get_scheduler()
    if not scheduler.running:
        scheduler.add_job(
            _daily_news_refresh,
            trigger="cron",
            hour=2,
            minute=0,
            id="daily_news_refresh",
            replace_existing=True,
        )
        scheduler.add_job(
            _weekly_employee_refresh,
            trigger="cron",
            day_of_week="sun",
            hour=3,
            minute=0,
            id="weekly_employee_refresh",
            replace_existing=True,
        )
        scheduler.start()
        logger.info("Scheduler started.")


def stop_scheduler():
    scheduler = get_scheduler()
    if scheduler.running:
        scheduler.shutdown(wait=False)
