"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.database import create_tables
from backend.app.scheduler import start_scheduler, stop_scheduler
from backend.app.api import companies, jobs, evaluation

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    start_scheduler()
    logger.info("LinkedIn Insights API started.")
    yield
    stop_scheduler()
    logger.info("LinkedIn Insights API shut down.")


app = FastAPI(
    title="LinkedIn Insights API",
    description="Auto-scrapes LinkedIn for AI/ML job market intelligence.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Streamlit runs on a different port locally
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(companies.router)
app.include_router(jobs.router)
app.include_router(evaluation.router)


@app.get("/health")
def health():
    return {"status": "ok"}
