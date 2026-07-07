"""
output.py — Serialise signal records to JSON and optionally SQLite.
"""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from utils.logger import get_logger

logger = get_logger(__name__)

OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)


def make_record(article: dict, result, score: int, reason: str) -> dict:
    """Assemble the canonical signal record shape."""
    return {
        "company": article.get("company", ""),
        "signal_type": "mass_hiring",
        "source_url": article.get("link", ""),
        "matched_keywords": result.matched_keywords,
        "signal_score": score,
        "detected_at": datetime.now(timezone.utc).isoformat(),
        "reason": reason,
        # Extra context — useful for debugging / demo
        "_meta": {
            "title": article.get("title", ""),
            "published": article.get("published", ""),
            "numeric_signals": result.numeric_signals,
            "largest_number": result.largest_number,
        },
    }


def save_json(records: list[dict], path: str | None = None) -> Path:
    """Write records to a JSON file. Returns the path written."""
    if path is None:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        path = OUTPUT_DIR / f"signals_{ts}.json"
    else:
        path = Path(path)

    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)

    logger.info(f"Saved {len(records)} records → {path}")
    return path


def save_sqlite(records: list[dict], db_path: str = "output/signals.db") -> None:
    """Upsert records into a local SQLite database."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS signals (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            company     TEXT,
            signal_type TEXT,
            source_url  TEXT UNIQUE,
            keywords    TEXT,
            score       INTEGER,
            detected_at TEXT,
            reason      TEXT,
            title       TEXT,
            published   TEXT
        )
        """
    )
    for r in records:
        cur.execute(
            """
            INSERT INTO signals
                (company, signal_type, source_url, keywords, score, detected_at, reason, title, published)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_url) DO UPDATE SET
                score       = excluded.score,
                detected_at = excluded.detected_at,
                reason      = excluded.reason
            """,
            (
                r["company"],
                r["signal_type"],
                r["source_url"],
                json.dumps(r["matched_keywords"]),
                r["signal_score"],
                r["detected_at"],
                r["reason"],
                r["_meta"]["title"],
                r["_meta"]["published"],
            ),
        )
    conn.commit()
    conn.close()
    logger.info(f"SQLite upsert complete → {db_path}")
