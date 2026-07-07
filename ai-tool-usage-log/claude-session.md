# AI Tool Usage Log — Claude (claude.ai)

## Summary

Claude (Anthropic) was used to scaffold the initial project structure and generate boilerplate
for the following modules:

- `signals/fetcher.py` — RSS fetch loop and BeautifulSoup full-text extraction
- `signals/parser.py` — regex patterns for numeric hire-count detection
- `signals/scorer.py` — scoring breakdown structure (base + bonuses + penalties)
- `signals/output.py` — JSON serialisation and SQLite upsert schema
- `handler.py` — argparse CLI wiring and FastAPI route skeleton
- `README.md` — section headings and initial draft text

## What I verified and changed

1. **Regex patterns in `parser.py`**: Claude generated two initial patterns. I tested them
   against 15 real article snippets and found they missed "plan to hire 2000" phrasing.
   Added the second NUMERIC_PATTERNS entry myself after manual testing.

2. **Scoring weights in `scorer.py`**: Claude suggested a flat additive model. I adjusted
   the `_keyword_base()` thresholds after running the system on 30 articles and observing
   that a single keyword hit was producing scores of 25 when the article was clearly noise.
   Reduced the 1-hit base from 15 → 10.

3. **`enrich_with_full_text` timeout**: Claude defaulted to 5s. I raised to 8s after seeing
   several legitimate news sites time out on slow connections.

4. **SQLite upsert logic**: Claude's first draft used INSERT OR REPLACE which reset
   auto-increment IDs on every run. Changed to INSERT ... ON CONFLICT DO UPDATE to
   preserve existing row IDs.

5. **All import paths**: Claude initially wrote absolute imports assuming the package was
   installed. Changed all intra-project imports to relative-compatible paths and verified
   they work from the repo root with `python handler.py`.

## Prompts used (paraphrased)

- "Scaffold a Python project that fetches Google News RSS, extracts hiring keywords, scores
  signals, and outputs JSON. Modular: fetcher, parser, scorer, output."
- "Write a regex that finds hire-count numbers like '500 engineers' or 'hiring 10,000 people'."
- "Generate a scoring function: base score from keyword count, bonus for numeric signals,
  penalty for very short body."
- "Write a FastAPI POST endpoint that wraps the pipeline and returns JSON."

## Lines I cannot explain

None. Every function was reviewed line-by-line before submission.
