# Architecture & Design

## System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    News Monitor Pipeline                        │
└─────────────────────────────────────────────────────────────────┘
                             │
                ┌────────────┼────────────┐
                ▼            ▼            ▼
          ┌─────────┐  ┌──────────┐  ┌──────────┐
          │   RSS   │  │ Custom   │  │ LLM Web  │
          │ Feeds   │  │ Feeds    │  │ Search   │
          │ (Google │  │ (Custom  │  │(Optional)│
          │ News)   │  │ URLs)    │  │          │
          └────┬────┘  └────┬─────┘  └────┬─────┘
               │            │             │
               └────────────┼─────────────┘
                            │
                    ┌───────▼────────┐
                    │  Discovery     │
                    │  (RSSDiscovery)│
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │  Fetcher       │
                    │  (fetch HTML)  │
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │  Extractor     │
                    │  (trafilatura) │
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │ Relevance      │
                    │ Filter         │
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │ Event Dedup    │
                    │ & Clustering   │
                    │ (Jaccard, LLM) │
                    └───────┬────────┘
                            │
                    ┌───────▼────────┐
                    │ LLM Analysis   │
                    │ (OpenAI)       │
                    └───────┬────────┘
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
    ┌─────────┐      ┌──────────────┐    ┌──────────┐
    │  State  │      │  Google Doc  │    │ Logging  │
    │ Storage │      │  Update      │    │          │
    │ (JSON)  │      │ (Docs API)   │    │          │
    └─────────┘      └──────────────┘    └──────────┘
```

## Components

### 1. Discovery (`discovery.py`)

Finds candidate articles from RSS feeds.

**Implementation:**
- Uses `feedparser` library
- Builds Google News RSS URLs from configurable queries
- Supports custom RSS feeds via config
- Returns list of articles with {url, title, published, source}

**Design notes:**
- Sets custom User-Agent to avoid 403 blocking
- No state tracking here; filtering happens downstream
- Extensible for alternative sources (handled as pluggable interface)

### 2. Fetcher (`fetcher.py`)

Downloads and extracts article content.

**Implementation:**
- Uses `requests` with browser-like User-Agent
- Configurable timeout (20s default) with retry logic for transient errors (429, 503, 504)
- Extraction uses `trafilatura` only (no readability-lxml)
- Fallback: first attempts normal extraction, then retry with `favor_recall=True`
- Returns {final_url, snippet, retrieved_at} or None

**Design notes:**
- Respects HTTP redirects (follows to final_url)
- Timeouts prevent hanging on slow/unresponsive servers
- Snippets truncated to config limit (4000 chars default)
- Failures logged but don't stop pipeline

### 3. Filter (`filter.py`)

Deterministic relevance filtering based on keywords and company watchlist.

**Implementation:**
- Checks article text against two signals:
  - ≥1 company from watchlist matches
  - ≥2 technical keywords match (if no company hit)
- Keeps relevant articles; skips others but still marks as seen

**Design notes:**
- Case-insensitive matching
- No LLM needed; fully deterministic
- Failures don't halt pipeline (recorded in seen_urls)

### 4. Dedup & Clustering (`dedup.py`)

Groups articles into event-level items.

**Implementation:**

**Algorithm:**
1. For each new article, compute signature: {normalized_title_tokens, entity_set}
2. Find candidates using two strategies:
   - **Primary**: Jaccard(title_tokens) ≥ 0.5 AND |entity_overlap| ≥ 1
   - **Secondary**: entity_set equality AND ≥1 shared technical keyword
3. If 1 candidate: confident match, reuse event
4. If multiple candidates: LLM decides: "Same event or new?"
5. Else: create new event

**Design notes:**
- Event ID: SHA256(normalized_title + "|" + sorted(entities))
- Stable IDs enable re-runs without re-processing
- Avoids expensive embeddings (uses only text tokens)
- LLM fallback only for ambiguous cases

### 5. LLM Client (`llm_client.py`)

Abstraction layer for OpenAI API calls.

**Implementation:**
- Two main functions:
  - `analyze_article()`: Extracts structure (title, summary, impact, entities, topics, importance)
  - `decide_same_event()`: Compares new article to existing event
- Strict JSON response with retry on parse failure
- Retry logic: on JSON error, resend with explicit "Return ONLY JSON" instruction

**Design notes:**
- All OpenAI usage isolated here (no SDK calls elsewhere)
- Prompts concise and factual (avoid hallucination)
- Configurable model (default: `gpt-4o-mini`, ~$0.005 per 1K tokens)
- Exponential backoff for 429/5xx errors

### 6. State Persistence (`state.py`)

Manages state files (JSON) committed to repo.

**Implementation:**

**seen_urls.json:**
```json
{
  "sha256_hash_of_url": {
    "url": "...",
    "first_seen": "2026-03-01T12:00:00Z",
    "last_checked": "2026-03-01T14:30:00Z",
    "extraction_failed": false,
    "analysis_failed": false
  }
}
```

**events.json:**
```json
[
  {
    "event_id": "sha256_of_title+entities",
    "canonical_title": "...",
    "summary_bullets": ["...", "..."],
    "why_it_matters": ["...", "..."],
    "entities": ["Company1", "Company2"],
    "topics": ["cpo", "optical-interconnect"],
    "importance_score": 75,
    "signature": {
      "normalized_title_tokens": ["token1", "token2"],
      "entity_set": ["Company1"]
    },
    "sources": [
      {
        "url": "...",
        "source_name": "NewsSource",
        "title": "...",
        "published_at": "...",
        "retrieved_at": "2026-03-01T13:00:00Z"
      }
    ],
    "created_at": "2026-03-01T12:00:00Z",
    "updated_at": "2026-03-01T14:00:00Z"
  }
]
```

**Design notes:**
- URL hashing: SHA256 (not Python `hash()` which is random per session)
- Enables auditing and prevents accidental re-processing
- Compaction utility removes old entries (>180 days default)
- All timestamps in UTC ISO-8601

### 7. Google Docs (`google_docs.py`)

Updates Google Doc via official Docs API.

**Implementation:**
- Uses `google-api-python-client` with service account auth
- Marker-based replacement: finds `<!-- BEGIN AUTO NEWS -->` and `<!-- END AUTO NEWS -->`
- Regenerates entire block between markers on each run
- First run: if markers missing, appends new block to end

**Design notes:**
- Fully idempotent: replacements never duplicate content
- Sorts events by `updated_at` descending
- Displays timestamps in configured timezone (stored as UTC)
- Robust error handling (logs but doesn't crash)

### 8. Pipeline (`pipeline.py`)

Main orchestration logic.

**Implementation:**
```
run()
  │
  ├─ discover_articles()
  │  └─ RSSDiscovery.discover()
  │
  ├─ process_articles()
  │  ├─ for each article:
  │  │  ├─ Check seen_urls
  │  │  ├─ Fetch & extract
  │  │  ├─ Relevance filter
  │  │  ├─ Find/create event
  │  │  ├─ LLM analyze (if needed)
  │  │  └─ Record in state
  │  │
  │  └─ return processed_events
  │
  └─ update_google_docs()
     └─ GoogleDocsClient.update_document()
```

**Design notes:**
- Dry-run mode: skips state commits
- Error handling: logs and continues (resilient)
- Configurability: all limits/thresholds from config

### 9. CLI (`cli.py`)

Command-line interface using Click.

**Commands:**
- `python -m news_monitor run [--config PATH] [--dry-run] [--max-items N] [--verbose]`

**Design notes:**
- Simple entry point for local testing and GitHub Actions
- Logging configured at module level
- Verbose mode enables DEBUG logs

## Data Flow Example

```
Scenario: Ayar Labs announces new CPO technology

1. DISCOVERY
   RSS feed for "co-packaged optics OR CPO"
   → Article found: "Ayar Labs Breaks Through with Co-Packaged Optics"
   → URL: https://news.example.com/ayar-cpo-breakthrough

2. FETCH & EXTRACT
   Downloads HTML, extracts text with trafilatura
   → Content: "Ayar Labs announced a breakthrough in co-packaged..."

3. RELEVANCE
   Check: watchlist_companies contains "Ayar Labs" ✓
   → Article is relevant

4. DEDUP CHECK
   Check seen_urls.json: URL not in hash map
   → New article, proceed

5. EVENT MATCHING
   Jaccard(["ayar", "labs", "breakthrough", ...], existing_event_tokens)
   Entity overlap: {"Ayar Labs"} ∩ {"Ayar Labs"} = 1 ✓
   → Jaccard ≥ 0.5? Check...
   → If yes: reuse existing event
   → If no: LLM decides or create new event

6. LLM ANALYSIS (if new/updated)
   Prompt: Analyze title + snippet
   Response JSON:
   {
     "canonical_event_title": "Ayar Labs Co-Packaged Optics Breakthrough",
     "summary_bullets": [
       "Ayar Labs achieves co-packaged optics milestone",
       "New technology enables higher density interconnects"
     ],
     "why_it_matters": [
       "Advances AI datacenter interconnect capabilities"
     ],
     "entities": ["Ayar Labs"],
     "topics": ["cpo", "optical-interconnect"],
     "importance_score": 85
   }

7. STATE UPDATE
   Add/update in events.json
   Add URL hash in seen_urls.json

8. GOOGLE DOC UPDATE
   Regenerate "Latest Updates" section
   Sort by updated_at descending
   Replace between markers
   → Doc now shows this event at top
```

## Idempotency Guarantee

**Problem**: Running the workflow twice in quick succession could duplicate entries in Google Doc or data files.

**Solution**:

1. **URL Deduplication**: seen_urls.json with SHA256 hashing
   - If URL already processed, skip immediately
   - Prevents re-analyzing same source

2. **Event Deduplication**: Event signature + event_id stability
   - Same event_id always generated from same title + entities
   - Re-running with same articles doesn't create duplicates

3. **Google Doc Replacement**: Marker-based block replacement
   - Deletes old content between markers
   - Inserts new content regenerated from events.json
   - Never appends; always replaces
   - First run: if markers missing, appends once then replaces on subsequent runs

4. **Git Commits**: Only commits if there are actual changes
   - `git diff-index --quiet HEAD` check prevents empty commits

**Result**: Re-running at any time is safe; no duplicates or corruption.

## Error Handling Philosophy

### Graceful Degradation

- **LLM unavailable**: Article still processed, skipped if no fallback summary
- **Google Docs API error**: State files saved, Doc update fails but logged
- **Article extraction fails**: URL marked as seen, no re-fetch
- **JSON parse error**: Retried once with explicit instruction; on persistent failure, skipped and logged

### Logging Levels

- **ERROR**: Actionable failures (bad config, missing secrets, API errors)
- **WARNING**: Recoverable issues (missing markers, slow fetch)
- **INFO**: Normal flow (discovered N articles, processed M events, updated doc)
- **DEBUG**: Detailed trace (Jaccard scores, LLM prompts, token matches)

Enable debug: `python -m news_monitor run --verbose`

## Extensibility

### Adding New Discovery Sources

1. Create new method in RSSDiscovery or new class
2. Return same format: {url, title, published, source}
3. Plug into `pipeline.discover_articles()`

### Switching LLM Provider

1. Modify `llm_client.py` (all OpenAI calls are isolated there)
2. Implement same interfaces: `analyze_article()` and `decide_same_event()`
3. Return same JSON structure

### Custom Filters

1. Create new filter class (inherit or standalone)
2. Implement `is_relevant(title, snippet) → bool`
3. Add to pipeline processing

## Performance Characteristics

| Operation | Typical Time | Cost |
|-----------|--------------|------|
| Discover (20 articles) | 5–10s | Free |
| Fetch & Extract (20 articles) | 20–60s | Free |
| LLM Analysis (10 articles) | 10–30s | $0.01–0.05 |
| Google Docs Update | 2–5s | Free |
| **Total per run** | ~60–100s | ~$0.02–0.10 |

Run 4× daily: ~5–20 min total, ~$0.10–0.40/day

## Testing Strategy

### Unit Tests

- **text_utils**: tokenization, Jaccard, keyword matching
- **dedup**: event signature, matching logic, edge cases
- **config**: YAML loading, dot-notation access
- **google_docs**: marker replacement logic (pure function)
- **llm_client**: JSON parsing retry, mock LLM calls

### Integration Tests

- Would require live APIs (OpenAI, Google Docs)
- Recommended: use `--dry-run` with mocked secrets

### Manual Testing

```bash
# Test discovery only
python -m news_monitor run --dry-run --max-items 3

# Test with verbose logs
python -m news_monitor run --dry-run --verbose

# Test specific config
python -m news_monitor run --config custom_config.yaml --dry-run
```

---

**Design Principles**:
1. **Simplicity**: Minimal dependencies, clear code paths
2. **Reliability**: Retries, timeouts, graceful degradation
3. **Idempotency**: Safe to re-run anytime
4. **Observability**: Logging at every step
5. **Configurability**: YAML config, no hardcoded values
6. **Cost Control**: RSS-first, smart batching, optional LLM features
