"""
parser.py — Keyword and numeric signal extraction from article text.
"""

import re
from dataclasses import dataclass, field

# --- Keyword groups -----------------------------------------------------------

HIRING_KEYWORDS = [
    "hiring",
    "hire",
    "recruitment",
    "recruit",
    "campus drive",
    "campus recruitment",
    "engineering hiring",
    "mass hiring",
    "bulk hiring",
    "talent acquisition",
    "job openings",
    "open positions",
    "we are hiring",
    "join our team",
]

EXPANSION_KEYWORDS = [
    "expansion",
    "scale up",
    "scaling up",
    "rapid growth",
    "headcount",
    "workforce growth",
    "team growth",
    "doubling the team",
]

# Combined pool for matching
ALL_KEYWORDS = HIRING_KEYWORDS + EXPANSION_KEYWORDS

# --- Numeric signal patterns --------------------------------------------------

# Matches "500 engineers", "1,000 hires", "10000+ new employees", etc.
NUMERIC_PATTERNS = [
    re.compile(
        r"\b(\d{1,3}(?:,\d{3})*|\d+)\s*\+?\s*"
        r"(?:new\s+)?"
        r"(?:engineers?|developers?|employees?|hires?|jobs?|positions?|roles?|people|staff|workers?)\b",
        re.IGNORECASE,
    ),
    # "plan to hire 2000", "hiring 500"
    re.compile(
        r"\b(?:hire|hiring|recruit(?:ing)?|add(?:ing)?)\s+(?:over\s+|more\s+than\s+|up\s+to\s+)?(\d{1,3}(?:,\d{3})*|\d+)\b",
        re.IGNORECASE,
    ),
]

LARGE_HIRE_THRESHOLDS = [500, 1000, 10000]


@dataclass
class ParseResult:
    matched_keywords: list[str] = field(default_factory=list)
    numeric_signals: list[int] = field(default_factory=list)
    largest_number: int = 0
    keyword_hit_count: int = 0
    has_large_hire_signal: bool = False
    expansion_keyword_hit: bool = False


def _normalise(text: str) -> str:
    return text.lower()


def extract_keywords(text: str) -> list[str]:
    """Return deduplicated list of matched keywords (case-insensitive)."""
    norm = _normalise(text)
    found = []
    for kw in ALL_KEYWORDS:
        if kw in norm:
            found.append(kw)
    return list(dict.fromkeys(found))  # preserve order, deduplicate


def extract_numeric_signals(text: str) -> list[int]:
    """Return list of hire-count integers found in text."""
    numbers = []
    for pattern in NUMERIC_PATTERNS:
        for match in pattern.finditer(text):
            raw = match.group(1).replace(",", "")
            try:
                numbers.append(int(raw))
            except ValueError:
                pass
    return numbers


def parse_article(article: dict) -> ParseResult:
    """
    Run full keyword + numeric extraction on an article.
    Uses full_text if available, else falls back to title + summary.
    """
    body = article.get("full_text") or ""
    if not body.strip():
        body = f"{article.get('title', '')} {article.get('summary', '')}"

    keywords = extract_keywords(body)
    numbers = extract_numeric_signals(body)
    largest = max(numbers, default=0)

    return ParseResult(
        matched_keywords=keywords,
        numeric_signals=numbers,
        largest_number=largest,
        keyword_hit_count=len(keywords),
        has_large_hire_signal=any(largest >= t for t in LARGE_HIRE_THRESHOLDS),
        expansion_keyword_hit=any(k in EXPANSION_KEYWORDS for k in keywords),
    )
