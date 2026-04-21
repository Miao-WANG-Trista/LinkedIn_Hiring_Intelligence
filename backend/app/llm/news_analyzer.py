"""Extract hiring/business signals from news article snippets using GPT-4o."""

import logging
from typing import Sequence

from pydantic import BaseModel

from backend.app.llm.openai_client import chat_structured
from backend.app.config import settings
from backend.app.scrapers.news_scraper import NewsArticleData

logger = logging.getLogger(__name__)

_SYSTEM = (
    "You are a talent intelligence analyst. Given a news article about a company, "
    "extract the single most relevant signal for a job seeker — what does this news "
    "imply about what kind of candidate the company wants right now? "
    "Be specific (e.g. which function, what experience, what background). "
    "If the article has no signal, return an empty string."
)


class NewsSignalResult(BaseModel):
    signal: str  # One concise sentence, or "" if no signal


def analyze_article(company_name: str, title: str, snippet: str) -> str:
    """Return a one-sentence hiring signal for a single article."""
    prompt = (
        f"Company: {company_name}\n"
        f"Article title: {title}\n"
        f"Article snippet: {snippet}\n\n"
        "What is the hiring signal from this news for a job seeker targeting this company?"
    )
    try:
        result = chat_structured(
            messages=[{"role": "user", "content": prompt}],
            response_model=NewsSignalResult,
            model=settings.openai_analysis_model,
            max_tokens=150,
            system_prompt=_SYSTEM,
        )
        return result.signal
    except Exception:
        logger.exception("Failed to analyze article: %s", title)
        return ""


def analyze_articles_batch(
    company_name: str,
    articles: Sequence[NewsArticleData],
) -> list[str]:
    """Return a list of signals, one per article (empty string if no signal)."""
    return [
        analyze_article(company_name, a.title or "", a.snippet or "")
        for a in articles
    ]
