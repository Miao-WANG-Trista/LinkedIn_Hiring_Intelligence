"""Classify job titles / employee titles into semantic role categories using GPT-4o-mini.

The model returns a list of matching category keys with a confidence flag.
Results are cached in-process to avoid re-classifying the same title twice.
"""

import logging
from functools import lru_cache

from pydantic import BaseModel

from backend.app.config import settings
from backend.app.llm.openai_client import chat_structured

logger = logging.getLogger(__name__)

_SYSTEM_TMPL = (
    "You are a recruiter who classifies job titles into predefined role categories. "
    "Given a job title (and optional description), return the matching category keys. "
    "Multiple categories are allowed if a role genuinely spans them. "
    "Return an empty list if none fit. "
    "Available categories:\n{categories}"
)


class ClassificationResult(BaseModel):
    categories: list[str]  # list of matching category keys


def _build_system_prompt() -> str:
    lines = [
        f"- {key}: {desc}"
        for key, desc in settings.role_categories.items()
    ]
    return _SYSTEM_TMPL.format(categories="\n".join(lines))


@lru_cache(maxsize=2048)
def classify_title(title: str, description_snippet: str = "") -> list[str]:
    """Return list of matching category keys for a given title.

    Results are memoized so repeated calls with the same title are free.
    """
    if not title:
        return []

    content = f"Job title: {title}"
    if description_snippet:
        # Truncate description to keep tokens low
        content += f"\nDescription (first 300 chars): {description_snippet[:300]}"

    try:
        result = chat_structured(
            messages=[{"role": "user", "content": content}],
            response_model=ClassificationResult,
            model=settings.openai_classify_model,
            max_tokens=100,
            system_prompt=_build_system_prompt(),
        )
        return result.categories
    except Exception:
        logger.exception("Failed to classify title: %s", title)
        return []


def classify_titles_batch(
    titles_and_descriptions: list[tuple[str, str]],
) -> list[list[str]]:
    """Classify a batch of (title, description) pairs. Returns one list per input."""
    return [classify_title(title, desc) for title, desc in titles_and_descriptions]
