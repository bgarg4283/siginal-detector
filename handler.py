"""
handler.py — CLI runner and lightweight FastAPI wrapper for the signal detector.

CLI usage:
    python handler.py --companies "Infosys" "TCS" "Wipro"
    python handler.py --companies "Amazon" --min-score 50 --no-full-text
    python handler.py --companies "Google" --sqlite

FastAPI usage:
    uvicorn handler:app --reload
    POST /detect   body: {"companies": ["Infosys", "TCS"], "min_score": 40}
"""

import argparse
import json
import sys
from pathlib import Path

from signals.fetcher import fetch_rss_articles, enrich_with_full_text
from signals.parser  import parse_article
from signals.scorer  import calculate_score, build_reason
from signals.output  import make_record, save_json, save_sqlite
from utils.logger    import get_logger

logger = get_logger("handler")


# ---------------------------------------------------------------------------
# Core pipeline
# ---------------------------------------------------------------------------

def run_pipeline(
    companies: list[str],
    min_score: int = 40,
    fetch_full_text: bool = True,
    max_articles_per_company: int = 15,
) -> list[dict]:
    """
    Full pipeline: fetch → enrich → parse → score → filter → return records.
    """
    all_records = []

    for company in companies:
        logger.info(f"=== Processing: {company} ===")
        articles = fetch_rss_articles(company, max_articles=max_articles_per_company)

        if not articles:
            logger.warning(f"[{company}] No articles found — skipping")
            continue

        for article in articles:
            if fetch_full_text:
                article = enrich_with_full_text(article)

            result = parse_article(article)

            # Skip articles with zero keyword matches — pure noise
            if result.keyword_hit_count == 0:
                continue

            score  = calculate_score(article, result)
            reason = build_reason(article, result, score)
            record = make_record(article, result, score, reason)

            if score >= min_score:
                all_records.append(record)
                logger.info(
                    f"  [score={score}] {article['title'][:80]}"
                )

    logger.info(f"Pipeline complete — {len(all_records)} records above min_score={min_score}")
    return all_records


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def cli():
    parser = argparse.ArgumentParser(
        description="Mass Hiring Signal Detector",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python handler.py --companies "Infosys" "TCS" "Wipro"
  python handler.py --companies "Amazon" --min-score 50
  python handler.py --companies "Google" "Meta" --sqlite --no-full-text
        """,
    )
    parser.add_argument(
        "--companies",
        nargs="+",
        required=True,
        help="One or more company names to scan",
    )
    parser.add_argument(
        "--min-score",
        type=int,
        default=40,
        help="Minimum confidence score to include in output (default: 40)",
    )
    parser.add_argument(
        "--no-full-text",
        action="store_true",
        help="Skip full-text fetch (faster, less accurate)",
    )
    parser.add_argument(
        "--sqlite",
        action="store_true",
        help="Also write results to output/signals.db (SQLite)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Custom output JSON path (default: output/signals_<timestamp>.json)",
    )
    parser.add_argument(
        "--max-articles",
        type=int,
        default=15,
        help="Max articles to fetch per company (default: 15)",
    )

    args = parser.parse_args()

    records = run_pipeline(
        companies=args.companies,
        min_score=args.min_score,
        fetch_full_text=not args.no_full_text,
        max_articles_per_company=args.max_articles,
    )

    if not records:
        logger.warning("No signal records produced. Try lowering --min-score or different companies.")
        sys.exit(0)

    json_path = save_json(records, path=args.output)
    print(f"\n✓ {len(records)} signal record(s) written → {json_path}")

    if args.sqlite:
        save_sqlite(records)
        print("✓ SQLite updated → output/signals.db")

    # Print pretty summary to stdout
    print("\n--- Signal Summary ---")
    for r in records:
        print(f"  [{r['signal_score']:3d}] {r['company']:<20} {r['_meta']['title'][:60]}")


# ---------------------------------------------------------------------------
# FastAPI app (optional — run with: uvicorn handler:app --reload)
# ---------------------------------------------------------------------------

try:
    from fastapi import FastAPI
    from pydantic import BaseModel

    app = FastAPI(title="Mass Hiring Signal Detector", version="1.0.0")

    class DetectRequest(BaseModel):
        companies: list[str]
        min_score: int = 40
        fetch_full_text: bool = True
        max_articles: int = 10

    @app.post("/detect")
    def detect(req: DetectRequest):
        records = run_pipeline(
            companies=req.companies,
            min_score=req.min_score,
            fetch_full_text=req.fetch_full_text,
            max_articles_per_company=req.max_articles,
        )
        return {"count": len(records), "signals": records}

    @app.get("/health")
    def health():
        return {"status": "ok"}

except ImportError:
    # FastAPI not installed — CLI-only mode
    pass


if __name__ == "__main__":
    cli()
