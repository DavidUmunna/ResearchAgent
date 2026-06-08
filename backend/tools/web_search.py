"""Web search tool — uses DuckDuckGo then fetches & cleans the top pages."""
from __future__ import annotations

import re
import time
import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from ddgs.exceptions import RatelimitException


def search_web(query: str, max_results: int = 5) -> list[dict]:
    """Return a list of {title, url, snippet} from DuckDuckGo, with exponential backoff on rate limit."""
    for attempt in range(4):
        try:
            results = []
            for r in DDGS(timeout=12).text(query, max_results=max_results):
                results.append(
                    {"title": r.get("title", ""), "url": r.get("href", ""), "snippet": r.get("body", "")}
                )
            return results
        except RatelimitException:
            if attempt < 3:
                time.sleep(2 ** attempt)  # 1s, 2s, 4s
            else:
                return [{"title": "Rate limited", "url": "", "snippet": "DuckDuckGo rate limit reached. Please try again in a moment."}]
        except Exception:
            return [{"title": "Search error", "url": "", "snippet": "Web search unavailable. Please try again."}]
    return []


def fetch_page(url: str, max_chars: int = 8000) -> str:
    """Download a webpage and return its cleaned plain-text content."""
    try:
        resp = requests.get(url, timeout=6, headers={"User-Agent": "ResearchBot/1.0"})
        resp.raise_for_status()
    except Exception as exc:
        return f"[Error fetching {url}: {exc}]"

    soup = BeautifulSoup(resp.text, "html.parser")

    # Remove noise elements
    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()

    text = soup.get_text(separator="\n")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text[:max_chars]
