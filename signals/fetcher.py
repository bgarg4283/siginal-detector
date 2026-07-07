"""
fetcher.py — Fetches news articles from Google News RSS for a given company.
"""

import feedparser
import requests
from bs4 import BeautifulSoup
from utils.logger import get_logger

logger = get_logger(__name__)

GOOGLE_NEWS_RSS = "https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; SignalDetector/1.0; +https://github.com/bgarg4283/signal-detector.git)"
    )
}


def build_query(company: str) -> str:
    """Build a focused query string for Google News RSS."""
    terms = ["hiring", "expansion", "scale up", "campus drive", "engineering hiring"]
    base = f'"{company}" ' + " OR ".join(terms)
    return base


def fetch_rss_articles(company: str, max_articles: int = 15) -> list[dict]:
    """
    Fetch articles from Google News RSS for a company.

    Returns a list of dicts with keys: title, link, published, summary, company.
    """
    query = build_query(company)
    url = GOOGLE_NEWS_RSS.format(query=requests.utils.quote(query))

    logger.info(f"[{company}] Fetching RSS: {url}")

    try:
        feed = feedparser.parse(url)
    except Exception as e:
        logger.error(f"[{company}] RSS parse error: {e}")
        return []

    articles = []
    for entry in feed.entries[:max_articles]:
        articles.append(
            {
                "company": company,
                "title": entry.get("title", ""),
                "link": entry.get("link", ""),
                "published": entry.get("published", ""),
                "summary": entry.get("summary", ""),
                "full_text": "",  # populated by enrich_with_full_text if needed
            }
        )

    logger.info(f"[{company}] Got {len(articles)} RSS entries")
    return articles


def enrich_with_full_text(article: dict, timeout: int = 8) -> dict:
    """
    Attempt to fetch and parse the full article body.
    Falls back to summary on failure — never raises.
    """
    url = article.get("link", "")
    if not url:
        return article

    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        # Strip scripts/styles
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        text = " ".join(soup.get_text(separator=" ").split())
        article["full_text"] = text[:6000]  # cap to keep memory bounded
    except Exception as e:
        logger.warning(f"Could not fetch full text for {url}: {e}")

    return article
