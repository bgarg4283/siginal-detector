"""
scorer.py — Confidence scoring for hiring signals.

Score range: 0–100.

Scoring breakdown
-----------------
Base score from keyword density          0–30
Bonus: expansion keyword matched        +10
Bonus: numeric hire signal present      +20
Bonus: large-hire threshold crossed     +10 / +15 / +20  (500 / 1000 / 10 000+)
Bonus: company name in title            +10
Penalty: very short body (< 100 chars)  -15
Penalty: keyword is only in title       -10 (noise reduction)

Rationale
---------
A score of 80+ means: hiring keyword found, a large numeric target mentioned,
  company name in the headline, and the article body is substantive.
A score of 40–60 means: some keywords matched but no numeric specificity —
  could still be a real signal but needs human review.
A score below 40 is treated as noise and is still stored but flagged low.
"""

from signals.parser import ParseResult, LARGE_HIRE_THRESHOLDS


def _keyword_base(hit_count: int) -> int:
    """Map keyword hit count to a 0–30 base score."""
    if hit_count == 0:
        return 0
    if hit_count == 1:
        return 10
    if hit_count == 2:
        return 18
    if hit_count <= 4:
        return 24
    return 30


def _numeric_bonus(result: ParseResult) -> int:
    bonus = 0
    if result.numeric_signals:
        bonus += 20
    n = result.largest_number
    if n >= LARGE_HIRE_THRESHOLDS[2]:   # 10 000+
        bonus += 20
    elif n >= LARGE_HIRE_THRESHOLDS[1]: # 1 000+
        bonus += 15
    elif n >= LARGE_HIRE_THRESHOLDS[0]: # 500+
        bonus += 10
    return bonus


def calculate_score(article: dict, result: ParseResult) -> int:
    """
    Return an integer confidence score 0–100.
    """
    score = 0

    # 1. Keyword base
    score += _keyword_base(result.keyword_hit_count)

    # 2. Expansion keyword bonus
    if result.expansion_keyword_hit:
        score += 10

    # 3. Numeric signal bonuses
    score += _numeric_bonus(result)

    # 4. Company name appears in title (reduces cross-company false positives)
    company = article.get("company", "").lower()
    title = article.get("title", "").lower()
    if company and company in title:
        score += 10

    # 5. Penalties
    body = article.get("full_text", "")
    if len(body) < 100:
        score -= 15  # very short body — probably no useful content

    # If all matches are in title only (no body), reduce confidence
    if body and result.keyword_hit_count > 0:
        body_lower = body.lower()
        all_in_title_only = all(
            kw not in body_lower for kw in result.matched_keywords
        )
        if all_in_title_only:
            score -= 10

    return max(0, min(100, score))


def build_reason(article: dict, result: ParseResult, score: int) -> str:
    """Generate a plain-English explanation for the score."""
    parts = []

    if result.keyword_hit_count:
        parts.append(
            f"Matched {result.keyword_hit_count} hiring keyword(s): "
            f"{', '.join(result.matched_keywords[:4])}"
        )

    if result.numeric_signals:
        parts.append(
            f"Detected hire-count figure(s): {result.numeric_signals[:3]}"
        )

    if result.has_large_hire_signal:
        parts.append(
            f"Largest number ({result.largest_number:,}) crosses a large-hire threshold"
        )

    if not parts:
        parts.append("No strong hiring signal found")

    if score >= 75:
        parts.append("High confidence — multiple corroborating signals")
    elif score >= 50:
        parts.append("Medium confidence — some signals present, review recommended")
    else:
        parts.append("Low confidence — weak or ambiguous signal")

    return ". ".join(parts) + "."
