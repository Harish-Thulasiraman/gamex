from dataclasses import dataclass, field
from datetime import date

import requests

from app.config import TAVILY_API_KEY

SEARCH_URL = "https://api.tavily.com/search"
MAX_PAGES = 5
MAX_TEXT = 1500  # characters kept from each page


@dataclass
class WebPage:
    """Has the same fields as KnowledgeChunk, so both can be used as sections."""

    heading: str
    content: str
    source: str
    platforms: str  # for web pages, this holds the published date
    game: str = "Web page"
    checked: date = field(default_factory=date.today)


def search_web(query: str) -> list[WebPage]:
    response = requests.post(
        SEARCH_URL,
        headers={"Authorization": f"Bearer {TAVILY_API_KEY}"},
        json={
            "query": query,
            "search_depth": "basic",  # 1 credit; "advanced" costs 2
            "max_results": MAX_PAGES,
            "include_published_date": True,
            "safe_search": True,
        },
        timeout=15,
    )
    response.raise_for_status()
    return [
        WebPage(
            heading=" ".join(page["title"].split()),
            content=page["content"][:MAX_TEXT],
            source=page["url"],
            platforms=f"published: {page.get('published_date') or 'unknown'}",
        )
        for page in response.json()["results"]
    ]