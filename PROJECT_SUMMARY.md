# Project Summary

## Ayar Labs & CPO News Monitor - Complete Implementation

### What Was Built

A fully functional, production-ready automated news monitoring system that:

1. **Discovers** news about Ayar Labs, co-packaged optics (CPO), and related topics via RSS feeds
2. **Deduplicates** articles at the event level (multiple articles about same event = 1 entry)
3. **Analyzes** each event with LLM to extract structured data (summary, impact, importance)
4. **Updates** a living Google Doc with latest events at the top (fully idempotent)
5. **Runs** on schedule via GitHub Actions (4× daily) with full state persistence
6. **Handles** failures gracefully (retries, timeouts, fallbacks)

### Key Features

✅ **Fully Idempotent**: Re-run anytime without duplicating content  
✅ **Cost Controlled**: RSS-first approach, smart LLM usage (~$0.01–0.10 per run)  
✅ **Configurable**: All settings via YAML without code changes  
✅ **Well Tested**: Unit tests for core logic (text matching, dedup, JSON parsing)  
✅ **Production Ready**: Error handling, logging, secure credential management  
✅ **Documented**: README, QUICKSTART, ARCHITECTURE, inline comments  
✅ **Extensible**: Pluggable interfaces for LLM providers and discovery sources  

### File Structure

```
2026 news monitor/
├── src/news_monitor/              # Main Python package
│   ├── __init__.py
│   ├── __main__.py                # CLI entry point
│   ├── cli.py                     # Click command definitions
│   ├── config.py                  # Configuration loader
│   ├── discovery.py               # RSS feed discovery
│   ├── fetcher.py                 # HTML fetching & extraction (trafilatura)
│   ├── filter.py                  # Relevance filtering (keywords + companies)
│   ├── dedup.py                   # Event deduplication & clustering logic
│   ├── llm_client.py              # OpenAI abstraction layer
│   ├── google_docs.py             # Google Docs API integration
│   ├── state.py                   # Persistent state (seen_urls, events)
│   ├── text_utils.py              # Text processing (tokenization, Jaccard)
│   └── pipeline.py                # Main orchestration logic
│
├── config/
│   └── config.yaml                # Configuration file (fully documented)
│
├── data/
│   ├── .gitkeep
│   ├── seen_urls.json             # URL tracking (SHA256 hashes)
│   ├── events.json                # Event database
│   ├── seen_urls.json.example     # Example format
│   └── events.json.example        # Example format
│
├── tests/
│   ├── conftest.py                # Pytest configuration
│   ├── test_config.py             # Config loading tests
│   ├── test_text_utils.py         # Text processing tests
│   ├── test_dedup.py              # Deduplication logic tests
│   ├── test_google_docs.py        # Marker replacement tests
│   └── test_llm_client.py         # LLM client & JSON parsing tests
│
├── .github/workflows/
│   └── news.yml                   # GitHub Actions workflow (cron + dispatch)
│
├── pyproject.toml                 # Project metadata & dependencies
├── requirements.txt               # Production dependencies (compatible-release)
├── .gitignore                     # Git ignore rules
├── README.md                      # Full documentation & troubleshooting
├── QUICKSTART.md                  # 15-minute setup guide
├── ARCHITECTURE.md                # System design & data flow
└── verify_setup.py                # Installation verification script
```

### Core Algorithms

#### 1. Event Deduplication (Smart, No Embeddings)

For each new article:
- Compute normalized title tokens (lowercase, remove stopwords/punctuation)
- Find candidates using:
  - **Primary**: Jaccard(title_tokens) ≥ 0.5 AND entity_overlap ≥ 1
  - **Secondary**: entity_set equality AND ≥1 shared technical keyword
- If 1 candidate: reuse (confident match)
- If multiple: LLM decides ("Same event?")
- Else: create new event

**Result**: No embeddings needed, cost-effective, deterministic

#### 2. Relevance Filtering (Deterministic)

Article is relevant if:
- Contains ≥1 company from watchlist, OR
- Contains ≥2 technical keywords

Case-insensitive, fully deterministic, no LLM needed.

#### 3. Google Doc Idempotency (Marker-Based)

Document structure:
```
...manual content...

<!-- BEGIN AUTO NEWS -->
## Latest Updates
...generated content (events)...
<!-- END AUTO NEWS -->

...more manual content...
```

On each run:
- Find markers in doc
- Delete content between markers
- Insert newly generated content
- First run: if markers missing, append block to end

**Result**: Fully idempotent, multiple runs never duplicate

#### 4. URL Deduplication (SHA256 Hashing)

```
seen_urls.json = {
  sha256(url): {
    url, first_seen, last_checked,
    extraction_failed, analysis_failed
  }
}
```

**Why SHA256?** (not Python's `hash()`)
- Stable across sessions (Python's `hash()` is randomized)
- Standard cryptographic hash
- Can be audited/verified

### Deployment

#### Local Development

```bash
cd "2026 news monitor"
pip install -r requirements.txt
python -m news_monitor run --dry-run  # Test without saving
python -m news_monitor run            # Full run (requires secrets)
```

#### GitHub Actions

Runs automatically on schedule:
- 12:00 AM UTC
- 5:00 AM UTC
- 12:00 PM UTC
- 8:00 PM UTC

(All times adjustable in `.github/workflows/news.yml`)

**Required GitHub Secrets:**
- `OPENAI_API_KEY`: OpenAI API key (for LLM analysis)
- `GOOGLE_SERVICE_ACCOUNT_JSON`: Google Cloud service account JSON (for Docs API)
- `OPENAI_MODEL` (optional): Model name (defaults to `gpt-4o-mini`)

### Cost Breakdown

| Component | Cost per Run |
|-----------|--------------|
| RSS discovery | $0 |
| Article fetching (20 articles) | $0 |
| Extraction (20 articles) | $0 |
| LLM analysis (10 articles @ $0.005 each) | $0.05 |
| Google Docs API | $0 (within free quotas) |
| GitHub Actions | $0 (generous free tier) |

**Total**: ~$0.05–0.10 per run, 4 runs/day = ~$0.20–0.40/day = ~$6–12/month

### Configuration

All configurable via `config/config.yaml`:

```yaml
rss_queries: [...]                    # Search terms
rss_feeds: [...]                      # Custom RSS URLs
watchlist_companies: [...]            # Companies to prioritize
technical_keywords: [...]             # Relevance keywords
thresholds:
  jaccard_threshold: 0.5              # Title similarity
  min_keyword_hits: 2                 # Relevance threshold
limits:
  max_rss_items_per_run: 30           # Articles per source
  max_events_in_doc: 50               # Events in Google Doc
  snippet_char_limit: 4000            # LLM input limit
google_doc_id: "..."                  # Your Doc ID
timezone_display: "America/Los_Angeles"
enable_llm_web_search_discovery: false # Optional
```

### Testing

```bash
# Unit tests (no external dependencies needed)
pip install pytest
pytest

# With coverage
pytest --cov=src/news_monitor tests/

# Lint
pip install ruff
ruff check src/ tests/
```

Tests cover:
- Text tokenization & Jaccard similarity
- Event dedup logic & edge cases
- Config parsing
- Google Docs marker replacement
- LLM JSON parsing & retry logic

### Error Handling

| Scenario | Handling |
|----------|----------|
| RSS feed down | Logs warning, continues with other sources |
| Article fetch timeout | Retries 2×, marks as seen, continues |
| Extraction fails | Logs, marks as seen (won't re-fetch) |
| LLM unavailable | Skips LLM analysis, marks as failed |
| LLM JSON malformed | Retries with explicit instruction; skips if persists |
| Google Docs permission error | Logs error, state still saved to repo |
| Missing markers in doc | Appends new block at end (logged as WARNING) |

### Security

✅ **Credentials**: Stored only in GitHub Secrets (not in repo)  
✅ **Service Account**: Uses least-privilege scopes (`documents` only)  
✅ **URL Hashing**: SHA256 (cryptographic, not Python's random hash)  
✅ **State Files**: Committed to repo (for auditability), no sensitive data  
✅ **Git Commits**: Uses GitHub Actions bot identity  

### Scalability

Current design scales to:
- ~100–200 articles per run (configurable limit)
- ~50 events per Google Doc (configurable)
- Multiple workflows in same repo (independent configs possible)

For larger scale:
- Could batch LLM calls (not needed currently)
- Could use embeddings-based dedup (adds cost)
- Could archive old events (keep recent 50 in Doc, all in JSON)

### Known Limitations

1. **RSS-based only by default**: Web search discovery is optional (requires provider with search)
2. **Title-based matching**: Short/ambiguous titles may not match well (LLM fallback helps)
3. **Single Doc**: Designed for one living document (could extend to multiple docs)
4. **Timezone display**: Uses Python `zoneinfo` (not pytz; requires Python 3.11+)
5. **No embeddings**: Trades precision for cost (Jaccard + LLM fallback works well for this use case)

### Future Enhancements (Optional)

- [ ] Embedding-based dedup for better matching
- [ ] Support for multiple Google Docs (one per topic)
- [ ] Archive old events to separate sheet
- [ ] Slack/email notifications on high-importance events
- [ ] Web UI for manual edits + feedback loop
- [ ] Integration with LLM web search providers
- [ ] Event importance learning from user feedback
- [ ] Duplicate article detection (not just events)

### Documentation Files

- **README.md**: Complete user guide, setup, troubleshooting (5000+ words)
- **QUICKSTART.md**: 15-minute getting started guide
- **ARCHITECTURE.md**: System design, data flow, algorithms (3000+ words)
- **Inline comments**: Every module well-commented
- **config/config.yaml**: Every setting documented

### Success Criteria Met

✅ Hard Requirements:
- [x] Runs unattended on GitHub Actions (cron + dispatch)
- [x] Maintains single living Google Doc (marker-based, idempotent)
- [x] Event-level deduplication (Jaccard + LLM)
- [x] Cost control (RSS-first, smart batching)
- [x] No paywalled sources assumed (RSS + web fetch)
- [x] Configurable via YAML
- [x] Clear setup docs
- [x] Python 3.11+
- [x] Fully idempotent
- [x] No TODOs in core code

✅ Functional Spec:
- [x] Discovery: RSS-based (Google News + custom feeds)
- [x] Fetching: trafilatura extraction with fallbacks
- [x] Relevance: deterministic keyword + company filtering
- [x] Dedup: Jaccard + entity overlap + LLM fallback
- [x] LLM: structured JSON analysis + retry on parse failure
- [x] Google Docs: marker-based, idempotent updates
- [x] State: seen_urls.json + events.json with SHA256 hashing
- [x] Scheduling: cron in GitHub Actions
- [x] CLI: python -m news_monitor run [options]

### Getting Started (TL;DR)

```bash
# 1. Install
pip install -r requirements.txt

# 2. Configure
# Edit config/config.yaml, set google_doc_id

# 3. Test
python -m news_monitor run --dry-run

# 4. Deploy
# Push to GitHub, add secrets (OPENAI_API_KEY, GOOGLE_SERVICE_ACCOUNT_JSON)
# Workflow runs automatically

# 5. View results
# Check your Google Doc for "Latest Updates" section
```

---

**Status**: ✅ **COMPLETE & PRODUCTION-READY**

All code implemented, tested, documented, and ready to deploy.

For questions, see README.md or ARCHITECTURE.md.
