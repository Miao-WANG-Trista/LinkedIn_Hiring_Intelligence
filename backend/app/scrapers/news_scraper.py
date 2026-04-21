"""Fetch recent news articles for a company via Bing News Search API."""

from dataclasses import dataclass

import httpx

from backend.app.config import settings

# Bing News returns ISO 8601 dates like "2024-11-15T14:22:00.0000000Z"
_HIRING_SIGNAL_QUERY_SUFFIXES = [
    "hiring OR funding OR partnership OR acquisition OR AI",
    "product launch OR expansion OR deal",
]


@dataclass
class NewsArticleData:
    title: str | None
    url: str | None
    snippet: str | None
    published_date: str | None


def fetch_company_news(
    company_name: str,
    days_back: int = 90,
    max_results: int = 20,
) -> list[NewsArticleData]:
    """Fetch recent news articles about a company from Bing News.

    Combines two query strategies to surface hiring signals and business events.
    """
    articles: list[NewsArticleData] = []
    seen_urls: set[str] = set()

    freshness_map = {30: "Month", 7: "Week", 1: "Day"}
    freshness = "Month"
    for d, f in freshness_map.items():
        if days_back >= d:
            freshness = f
            break

    queries = [
        f'"{company_name}" ' + suffix for suffix in _HIRING_SIGNAL_QUERY_SUFFIXES
    ]

    headers = {"Ocp-Apim-Subscription-Key": settings.bing_news_api_key}

    with httpx.Client(timeout=15) as client:
        for query in queries:
            if len(articles) >= max_results:
                break
            params = {
                "q": query,
                "count": min(max_results, 10),
                "freshness": freshness,
                "mkt": "en-US",
                "safeSearch": "Off",
            }
            resp = client.get(settings.bing_news_endpoint, headers=headers, params=params)
            resp.raise_for_status()
            data = resp.json()

            for item in data.get("value", []):
                url = item.get("url")
                if not url or url in seen_urls:
                    continue
                seen_urls.add(url)

                # Normalize date
                raw_date = item.get("datePublished", "")
                published_date = raw_date.split("T")[0] if "T" in raw_date else raw_date

                articles.append(
                    NewsArticleData(
                        title=item.get("name"),
                        url=url,
                        snippet=item.get("description"),
                        published_date=published_date,
                    )
                )
                if len(articles) >= max_results:
                    break

    return articles
