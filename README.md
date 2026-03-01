# Ayar Labs & CPO News Monitor

Automated news discovery, deduplication, and publication system that monitors emerging news about Ayar Labs, co-packaged optics (CPO), and related optical interconnect technologies. Runs on schedule via GitHub Actions and maintains a living Google Doc with the latest updates.

## Features

- **Automatic News Discovery** via RSS feeds (Google News, industry feeds)
- **Content Deduplication** at the event level using Jaccard similarity + LLM-assisted matching
- **Smart Relevance Filtering** based on company watchlist and technical keywords
- **LLM-Powered Analysis** to extract structured information: summary, impact, importance score
- **Living Google Doc** updated with latest events at the top (fully idempotent)
- **Local State Tracking** to avoid re-processing and enable auditing
- **Configurable Everything** via YAML without touching code
- **Cost Control** through RSS-first approach and smart batching
- **Fully Idempotent** – re-runs never duplicate content

## Quick Start

### 1. Clone and Setup

```bash
# Clone repository
git clone <repo-url>
cd "2026 news monitor"

# Create Python virtual environment (optional but recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Google Cloud Service Account

This system needs a Google service account to update the Google Doc.

#### Step A: Create service account in Google Cloud Console

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Select or create a project
3. Enable the **Google Docs API**:
   - Search for "Google Docs API" in the API library
   - Click "Enable"
4. Create a service account:
   - Go to "Service Accounts" (in the sidebar under IAM)
   - Click "Create Service Account"
   - Name: "news-monitor" (any name)
   - Click "Create and Continue"
   - Skip optional steps, click "Done"
5. Create and download a JSON key:
   - Click the service account email you just created
   - Go to "Keys" tab
   - Click "Add Key" → "Create new key"
   - Select "JSON"
   - A JSON file will download; keep it safe

#### Step B: Create Google Doc

1. Create a new Google Doc in your Google Drive
2. Share it with the service account email (visible in the JSON file as `client_email`)
   - Grant "Editor" access
3. Copy the Doc ID from the URL: `docs.google.com/document/d/{DOC_ID}/edit`
4. Add this ID to `config/config.yaml` under `google_doc_id`

### 3. Configure GitHub Secrets

For GitHub Actions to run automatically and update your doc:

1. Go to your GitHub repository → **Settings** → **Secrets and variables** → **Actions**
2. Add the following secrets:
   - **OPENAI_API_KEY**: Your OpenAI API key (get from https://platform.openai.com/api-keys)
   - **OPENAI_MODEL** (optional): Model name, e.g., `gpt-4o-mini` or `gpt-4` (defaults to `gpt-4o-mini`)
   - **GOOGLE_SERVICE_ACCOUNT_JSON**: The entire JSON file contents (as a multiline secret)

**To add GOOGLE_SERVICE_ACCOUNT_JSON:**
```bash
# Option A: Manually copy-paste the JSON file contents into the secret
# Option B: Command line (if using GitHub CLI)
gh secret set GOOGLE_SERVICE_ACCOUNT_JSON < ~/Downloads/service-account-key.json
```

### 4. Verify Configuration

Edit `config/config.yaml`:
- Update `google_doc_id` with your Doc ID
- (Optional) Adjust `rss_queries`, `watchlist_companies`, and `technical_keywords`
- (Optional) Adjust scheduling times in `.github/workflows/news.yml`

### 5. Run Locally (Optional)

Test the system before it runs on schedule:

```bash
# Dry run (prints what would happen, doesn't commit)
python -m news_monitor run --dry-run

# Full run (processes articles, updates Doc, commits changes)
python -m news_monitor run

# Verbose output
python -m news_monitor run --verbose
```

### 6. Schedule is Live

The workflow is set to run at:
- **12:00 AM UTC** (4 PM PST)
- **5:00 AM UTC** (9 PM PST)
- **12:00 PM UTC** (4 AM PST)
- **8:00 PM UTC** (12 PM PST)

Adjust the cron expressions in `.github/workflows/news.yml` if needed. All times are **UTC**.

## How It Works

### Discovery (RSS-based, default)

1. **RSS Feeds**: Fetches from Google News RSS searches for configurable queries + any custom feeds
2. **Parsing**: Extracts URL, title, published date from each item
3. **Deduplication**: Checks `data/seen_urls.json` to skip already-seen URLs

### Content Processing

1. **Fetch**: Downloads HTML with browser-like headers, respects timeouts and retries
2. **Extract**: Uses `trafilatura` to extract main article text (no full page parsing)
3. **Relevance Filter**: Matches against watchlist companies and technical keywords
   - Keeps articles that mention ≥1 company OR ≥2 technical keywords
   - Skips everything else (still marks as seen to avoid re-fetching)

### Event-Level Deduplication

Multiple articles about the same event are grouped into one event:

1. **Signature Matching**: Title token Jaccard similarity ≥ threshold (0.5) + entity overlap ≥ 1
2. **Fallback**: If ambiguous, uses LLM to decide: "Is this the same event as [existing event]?"
3. **New Event**: If no match, creates new event

Each event has:
- `canonical_title`: Best title for the event
- `summary_bullets`: 3–6 key facts
- `why_it_matters`: 2 bullet points on impact
- `entities`: Companies mentioned
- `topics`: Controlled list (CPO, optical-interconnect, silicon-photonics, chiplet, etc.)
- `importance_score`: 0–100
- `sources`: Array of all articles mentioning this event (URL, title, published date)

### LLM Analysis

For new or updated events:
- Calls OpenAI API (default: `gpt-4o-mini`, very cheap)
- Extracts structured info: title, summary, impact, entities, topics, importance
- **Cost**: ~$0.001–0.01 per article
- **JSON Parsing**: Robust retry on parse failure with explicit instruction

### Google Doc Update (Idempotent)

Updates a living Google Doc with the latest events:

1. **Marker-based replacement**: Finds `<!-- BEGIN AUTO NEWS -->` and `<!-- END AUTO NEWS -->` markers
2. **Regeneration**: Sorts events by `updated_at` descending, limits to 50 most recent
3. **First run**: If markers missing, appends new block to end of doc
4. **Thread-safe**: Multiple workflow runs won't duplicate content because we replace, not append

### State Files

All state committed to repo for auditability and to enable re-running anytime:

- **`data/seen_urls.json`**: Map of `url_hash` → {url, first_seen, last_checked, extraction_failed, analysis_failed}
  - Hash: SHA256 (not Python's built-in `hash()`, which is random)
  - Prevents re-fetching the same URL forever
  - Can be compacted by removing entries >180 days old

- **`data/events.json`**: Array of event objects
  - Each event has all info: sources, summary, entities, etc.
  - Sorted for readability
  - Committed to repo for history/auditing

## Configuration

### `config/config.yaml`

#### `rss_queries`
List of Google News RSS search queries. Examples:
```yaml
rss_queries:
  - "Ayar Labs"
  - "co-packaged optics OR CPO"
  - "optical interconnect AND (datacenter OR AI)"
```

#### `rss_feeds`
Custom RSS feed URLs (optional). Useful for industry newsletters or company blogs.

#### `watchlist_companies`
Companies to prioritize. Any article mentioning these is relevant.

#### `technical_keywords`
Words that indicate relevance. Articles with 2+ of these (when no company match) are kept.

#### `thresholds`
- `jaccard_threshold`: How similar article titles must be to match existing events (0–1, default 0.5)
- `min_keyword_hits`: Min technical keywords for relevance (default 2)
- `min_company_hits`: Min company matches for relevance (default 1)

#### `limits`
- `max_rss_items_per_run`: Cap on articles fetched per source (default 30)
- `max_events_in_doc`: Max events to show in Google Doc (default 50)
- `snippet_char_limit`: Truncation for article snippets sent to LLM (default 4000)
- `seen_url_retention_days`: Keep URL records for this many days (default 180)

#### `google_doc_id`
Your Google Doc ID.

#### `timezone_display`
Timezone for timestamps in the Doc (e.g., "America/Los_Angeles", "Europe/London"). Stored as UTC, displayed in this zone.

#### `enable_llm_web_search_discovery` (Advanced)
If `true`, enables optional LLM web search (requires provider with search capability). Default: `false`. RSS-only mode is recommended and the default.

#### `llm_web_search_queries` (Advanced)
Queries for LLM web search if enabled.

## Troubleshooting

### Cron Schedule Delays or Skips

GitHub Actions cron is approximate. Runs may be delayed up to 30 minutes or occasionally skipped during high load. **The system is fully idempotent** — re-running manually is always safe:

1. Go to **Actions** → **News Monitor** (workflow)
2. Click **Run workflow** → **Run workflow** (main branch)

No duplicates will appear in the Doc or data files.

### Google Docs Permission Error

If you see `"Permission denied"` or `"Access forbidden"`:

1. Verify the Google Doc exists and is accessible
2. Verify you've shared it with the service account email from the JSON key
3. Verify the `google_doc_id` in `config/config.yaml` is correct
4. Check `GOOGLE_SERVICE_ACCOUNT_JSON` secret is properly set (should be the full JSON contents)

### Missing Markers in Google Doc

If markers are deleted or the doc is empty on first run:
- The system will append a new block at the end of the doc
- Check the log for warning: `"Markers not found in doc — appending new block"`
- Next run will replace just this block, keeping the rest of the doc intact

### LLM JSON Parse Errors

Rare, but if the LLM returns malformed JSON:
1. System automatically retries with explicit instruction: "Return ONLY valid JSON"
2. If retry fails, article is skipped and logged
3. Article is still marked as seen (won't be re-fetched)

Check logs for `analysis_failed=true` in `data/seen_urls.json`.

### GITHUB_TOKEN Commit Failures

The workflow uses `GITHUB_TOKEN` (automatically provided by GitHub Actions) to commit state files back to the repo. If commits fail:

1. Verify branch protection rules aren't blocking automated commits
2. Check that the workflow has `permissions: contents: write`
3. If using a PAT, verify it has `repo` scope

## Optional: LLM Web Search Discovery

By default, the system uses RSS feeds (fast, low-cost, reliable). Optionally, you can enable LLM-powered web search:

```yaml
enable_llm_web_search_discovery: true
llm_web_search_queries:
  - "latest news Ayar Labs"
  - "CPO optical interconnect 2026"
```

**Important**: This requires an LLM provider with web search capability. OpenAI's basic API does NOT support web search. You would need:
- OpenAI with Browsing (if available in your plan)
- Alternative provider (e.g., Anthropic with web search, Perplexity API, etc.)

Modify `llm_client.py` to support alternative providers. Documentation is in the code.

## Cost Estimation

| Component | Cost |
|-----------|------|
| RSS discovery | Free (Google News, standard feeds) |
| Article fetching | Free (HTTP requests) |
| LLM analysis | ~$0.001–0.01 per article (using gpt-4o-mini) |
| Google Docs API | Free (within quotas) |
| GitHub Actions | Free (generous free tier) |

**Example**: 50 articles per run × 4 runs/day × $0.005/article = ~$1/day.

## Development

### Running Tests

```bash
# Install dev dependencies
pip install pytest pytest-cov

# Run tests
pytest

# With coverage
pytest --cov=src/news_monitor tests/
```

### Linting

```bash
pip install ruff
ruff check src/ tests/
ruff format src/ tests/
```

### Project Structure

```
.
├── src/news_monitor/          # Main package
│   ├── __init__.py
│   ├── __main__.py            # CLI entry point
│   ├── cli.py                 # Click CLI commands
│   ├── config.py              # Configuration loader
│   ├── discovery.py           # RSS discovery
│   ├── fetcher.py             # Article fetching & extraction
│   ├── filter.py              # Relevance filtering
│   ├── dedup.py               # Event deduplication
│   ├── llm_client.py          # LLM abstraction
│   ├── google_docs.py         # Google Docs integration
│   ├── state.py               # State persistence (seen_urls, events)
│   ├── text_utils.py          # Text processing utilities
│   └── pipeline.py            # Main orchestration
├── config/
│   └── config.yaml            # Configuration file
├── data/
│   ├── seen_urls.json         # Seen URL tracking
│   └── events.json            # Event database
├── tests/
│   ├── conftest.py
│   ├── test_*.py              # Unit tests
├── .github/workflows/
│   └── news.yml               # GitHub Actions workflow
├── pyproject.toml             # Project metadata
├── requirements.txt           # Dependencies
├── README.md                  # This file
└── .gitignore
```

## License

MIT

## Support

For issues, questions, or feature requests, open an issue on the repository or contact the team.

---

**Last Updated**: March 2026
