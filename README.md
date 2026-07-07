# Mass Hiring Signal Detector

Detects when a company is entering a large-scale hiring phase by scanning Google News RSS
feeds, extracting hiring keywords and numeric targets, scoring confidence, and emitting
structured JSON signal records.

---

## Setup and Run

### Requirements

- Python 3.10+
- Internet access (Google News RSS is fetched live)

### Install dependencies

```bash
git clone https://github.com/YOUR_USERNAME/signal-detector.git
cd signal-detector
pip install -r requirements.txt
```

### Run via CLI

```bash
# Basic — scan three companies, output JSON
python handler.py --companies "Infosys" "TCS" "Wipro"

# Raise minimum score threshold
python handler.py --companies "Amazon" "Google" --min-score 60

# Skip full-text fetch (faster, uses only RSS headline + snippet)
python handler.py --companies "Zomato" "Swiggy" --no-full-text

# Also write to SQLite
python handler.py --companies "Infosys" --sqlite

# Custom output path
python handler.py --companies "Flipkart" --output output/flipkart.json
```

Output JSON is written to `output/signals_<timestamp>.json` by default.
A sample output file is included at `output/sample_signals.json`.

### Run via FastAPI (optional)

```bash
uvicorn handler:app --reload
```

Then POST to `http://localhost:8000/detect`:

```json
{
  "companies": ["Infosys", "TCS"],
  "min_score": 50
}
```

---

## Data Ingestion Approach

**Primary source: Google News RSS**

URL pattern:
```
https://news.google.com/rss/search?q="CompanyName"+(hiring+OR+expansion+OR+"scale+up")&hl=en-US&gl=US&ceid=US:en
```

I chose Google News RSS because:

1. It aggregates across hundreds of publishers (Economic Times, Mint, Reuters, TechCrunch,
   company press releases picked up by news wires) in a single request — far better signal
   density than scraping individual career pages.
2. It is free, requires no API key, and has no rate limit that affected normal usage (15 articles
   per company per run).
3. The RSS `<summary>` field includes enough snippet text to run keyword matching without
   a full-text fetch, allowing a fast no-full-text mode.

**Secondary enrichment: full article body**

For each RSS entry, the system optionally fetches the linked article and strips it to plain
text using BeautifulSoup. This gives the numeric-signal regex patterns something to work
on beyond the headline. Full-text fetch is skipped on timeout (8 s) or HTTP error and the
system falls back to the RSS summary — the pipeline never blocks on a bad URL.

**What I had to work around**

- Google News RSS returns redirect URLs (e.g. `news.google.com/articles/...`) that resolve
  to the publisher. BeautifulSoup handles the final HTML fine, but some publishers
  (paywalled FT, Bloomberg) return 403 or a login wall. The system logs a warning and
  continues — it does not crash on failed enrichment.
- RSS summaries sometimes contain HTML entities (`&amp;`, `&quot;`). feedparser decodes
  these automatically; no manual handling needed.
- A handful of Indian regional news sites return charset-misdetected bytes. Requests'
  `resp.text` handles most cases; remaining garbled text simply produces zero keyword
  matches and gets filtered out.

---

## Scoring Logic

Scores run from 0 to 100. The formula is additive with penalties.

### Component breakdown

| Component | Points |
|-----------|--------|
| Keyword base (1 match) | 10 |
| Keyword base (2 matches) | 18 |
| Keyword base (3–4 matches) | 24 |
| Keyword base (5+ matches) | 30 |
| Expansion keyword matched (`expansion`, `scale up`, …) | +10 |
| Any numeric hire-count figure present | +20 |
| Largest figure ≥ 500 | +10 |
| Largest figure ≥ 1 000 | +15 |
| Largest figure ≥ 10 000 | +20 |
| Company name appears in article title | +10 |
| Body text < 100 chars (no useful content fetched) | −15 |
| All keyword matches are title-only, not in body | −10 |

### What a score means in practice

**80–100** — Strong signal. Multiple hiring keywords matched in the body, a numeric hire
target was found, and the company name is in the headline. Example: *"Infosys to hire
50,000 freshers in FY2025 campus drive."* Very likely a real mass-hiring announcement.
Recommend direct outreach.

**50–79** — Moderate signal. Keywords matched but either no numeric target or a small
figure (< 500). Could be a general "we are always hiring" PR piece or a real ramp that
hasn't been quantified publicly yet. Worth a human review before outreach.

**40–49** — Weak signal. Typically a single keyword hit in a short snippet, no number, and
the company name may only appear in the title. High false-positive risk. Stored in output
but should not trigger automated outreach.

**Below 40** — Filtered out by default (`--min-score 40`). Pure noise: the article mentioned
"hiring" in passing (e.g. "markets are hiring up ahead of results") with no hiring intent.

### What the score cannot capture

- **Tone and context** — "Company X avoids mass hiring" will match the keyword `hiring`
  and may score 40+. The system has no negation detection.
- **Source credibility** — A speculative blog post and a Reuters wire carry the same weight.
- **Recency within the RSS window** — RSS returns last ~30 days; the system does not
  down-weight older articles.
- **Duplicate articles** — Multiple outlets covering the same announcement each produce
  a separate record. Deduplication by URL is handled in the SQLite upsert but not in
  the JSON output.

---

## Assumptions and Limitations

### Assumptions made

1. **Google News RSS is a sufficient proxy for public hiring signals.** I assumed that
   companies making large hiring announcements will be covered by at least one indexed
   news source. This holds for large-cap companies but breaks for smaller or private firms
   that do not issue press releases.

2. **Hiring intent is expressed in English.** The system only matches English keywords.
   Indian companies sometimes issue Hindi or regional-language press releases; those
   are missed entirely.

3. **A numeric figure adjacent to a hire-related word is a hire count.** The regex matches
   "500 engineers" and "hire 1,000 people" but could also match "500 engineers already
   laid off" — the system does not distinguish positive from negative hiring news.

4. **Article body text is the authoritative signal.** If a company's actual careers page
   lists 800 open roles but no news article covers it, the system will not detect it.

### Known failure modes

- **False positives from generic HR content** — Articles titled "How to ace your hiring
  process" will match keywords. Mitigated by requiring company name in title (+10) and
  penalising keyword-only-in-title (−10), but not eliminated.
- **False negatives for private announcements** — Announcements shared only on
  LinkedIn or internal memos are invisible to this system.
- **Rate sensitivity** — Running the system against 20+ companies in quick succession
  may trigger Google's RSS throttle (returns empty feed). The system logs a warning but
  does not retry with backoff.

### What I would fix first with more time

1. **Negation detection** — A simple check for "not hiring", "freeze", "layoff", "rescind"
   within a 10-word window of a matched keyword would cut false positives significantly.
2. **Source deduplication** — Cluster articles by a fingerprint of the title to collapse
   10 re-publications of the same Reuters wire into one record.
3. **LinkedIn Jobs API / Naukri scraper** — Direct job-posting count is a much stronger
   signal than news coverage. Adding a second data layer and combining scores would
   push confidence much higher.
4. **Exponential backoff on RSS fetch** — Retry failed or empty RSS responses 2–3 times
   before giving up.
