"""Shared OpenAI client with retry logic and token usage logging."""

import logging
from typing import Any, Type, TypeVar

from openai import OpenAI
from pydantic import BaseModel
from tenacity import retry, stop_after_attempt, wait_exponential

from backend.app.config import settings

logger = logging.getLogger(__name__)

_client: OpenAI | None = None

T = TypeVar("T", bound=BaseModel)


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=settings.openai_api_key)
    return _client


@retry(wait=wait_exponential(multiplier=1, min=2, max=30), stop=stop_after_attempt(4))
def chat_structured(
    messages: list[dict[str, Any]],
    response_model: Type[T],
    model: str | None = None,
    max_tokens: int = 1000,
    system_prompt: str | None = None,
) -> T:
    """Call OpenAI chat with structured JSON output parsed into a Pydantic model.

    Uses response_format with json_schema for reliable structured output.
    """
    client = get_client()
    resolved_model = model or settings.openai_analysis_model

    full_messages: list[dict[str, Any]] = []
    if system_prompt:
        full_messages.append({"role": "system", "content": system_prompt})
    full_messages.extend(messages)

    response = client.beta.chat.completions.parse(
        model=resolved_model,
        messages=full_messages,
        response_format=response_model,
        max_tokens=max_tokens,
    )

    usage = response.usage
    if usage:
        logger.debug(
            "OpenAI %s | prompt=%d completion=%d cached=%d",
            resolved_model,
            usage.prompt_tokens,
            usage.completion_tokens,
            getattr(usage, "prompt_tokens_details", {}).get("cached_tokens", 0) if hasattr(usage, "prompt_tokens_details") else 0,
        )

    return response.choices[0].message.parsed


@retry(wait=wait_exponential(multiplier=1, min=2, max=30), stop=stop_after_attempt(4))
def chat_text(
    messages: list[dict[str, Any]],
    model: str | None = None,
    max_tokens: int = 500,
    system_prompt: str | None = None,
) -> str:
    """Call OpenAI chat and return plain text content."""
    client = get_client()
    resolved_model = model or settings.openai_analysis_model

    full_messages: list[dict[str, Any]] = []
    if system_prompt:
        full_messages.append({"role": "system", "content": system_prompt})
    full_messages.extend(messages)

    response = client.chat.completions.create(
        model=resolved_model,
        messages=full_messages,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content or ""
