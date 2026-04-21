"""Bootstrap the database with seed companies and trigger initial scrapes.

Usage:
    python -m scripts.seed_data [--employees] [--jobs] [--news]

Flags control which scrapes to trigger. With no flags, only companies are inserted.
"""

import argparse
import json
import logging
import sys
from pathlib import Path

# Ensure project root is on sys.path when run directly
sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.app.database import create_tables, SessionLocal
from backend.app.models.company import Company
from backend.app.models.user_profile import ScrapeRun
from backend.app.api.companies import _run_employee_scrape, _run_news_scrape
from backend.app.api.jobs import _run_job_scrape

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s")
logger = logging.getLogger(__name__)

SEED_FILE = Path(__file__).parent / "seed_companies.json"


def main():
    parser = argparse.ArgumentParser(description="Seed companies and optionally trigger scrapes.")
    parser.add_argument("--employees", action="store_true", help="Trigger employee scrapes")
    parser.add_argument("--jobs", action="store_true", help="Trigger job scrapes for common AI keywords")
    parser.add_argument("--news", action="store_true", help="Trigger news scrapes")
    args = parser.parse_args()

    create_tables()
    db = SessionLocal()

    seeds = json.loads(SEED_FILE.read_text())

    for entry in seeds:
        existing = db.query(Company).filter(Company.name == entry["name"]).first()
        if existing:
            logger.info("Already tracked: %s", entry["name"])
            company = existing
        else:
            company = Company(name=entry["name"], linkedin_url=entry.get("linkedin_url"))
            db.add(company)
            db.commit()
            db.refresh(company)
            logger.info("Added company: %s (id=%d)", company.name, company.id)

        if args.employees and company.linkedin_url:
            run = ScrapeRun(
                actor_id="harvestapi/linkedin-company-employees",
                company_id=company.id,
                status="pending",
            )
            db.add(run)
            db.commit()
            db.refresh(run)
            logger.info("Starting employee scrape for %s...", company.name)
            _run_employee_scrape(
                run_id=run.id,
                company_id=company.id,
                linkedin_url=company.linkedin_url,
                location=None,
                title_filter=None,
                max_results=300,
                mode="FULL",
            )

        if args.news:
            run = ScrapeRun(actor_id="bing-news", company_id=company.id, status="pending")
            db.add(run)
            db.commit()
            db.refresh(run)
            logger.info("Starting news scrape for %s...", company.name)
            _run_news_scrape(run.id, company.id, company.name)

        if args.jobs:
            ai_keywords = ["AI Engineer", "ML Engineer", "Solutions Engineer AI", "Forward Deployed Engineer"]
            for kw in ai_keywords:
                run = ScrapeRun(
                    actor_id="curious_coder/linkedin-jobs-scraper",
                    company_id=company.id,
                    status="pending",
                )
                db.add(run)
                db.commit()
                db.refresh(run)
                logger.info("Starting job scrape: %s @ %s...", kw, company.name)
                _run_job_scrape(
                    run_id=run.id,
                    keyword=kw,
                    company_id=company.id,
                    company_name=company.name,
                    location=None,
                    date_posted="past-month",
                    max_results=100,
                )

    db.close()
    logger.info("Seed complete.")


if __name__ == "__main__":
    main()
