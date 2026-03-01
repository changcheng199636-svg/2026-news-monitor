# Quick Start Guide

Get the Ayar Labs News Monitor running in 15 minutes.

## Prerequisites

- Python 3.11 or higher
- Google account (for Google Docs)
- OpenAI API key (optional for testing, required for production)
- GitHub account (if using GitHub Actions)

## 5-Minute Local Setup

### 1. Install Dependencies

```bash
cd "2026 news monitor"
pip install -r requirements.txt
```

### 2. Verify Installation

```bash
python verify_setup.py
```

### 3. Run Dry Run (No Credentials Needed)

```bash
python -m news_monitor run --dry-run --max-items 5
```

This will:
- Discover 5 news articles per RSS source
- Process them through the pipeline
- Show what would happen (without saving anything)

Expected output:
```
INFO:news_monitor.discovery:Discovered 15 articles
INFO:news_monitor.pipeline:Processing article: [title]...
INFO:news_monitor.filter:Article relevant: ...
[DRY RUN] Would save event ...
```

## Full Setup with Google Docs (30 minutes)

### Step 1: Google Cloud Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project (or select existing)
3. Enable Google Docs API:
   - Search "Google Docs API" in API library
   - Click "Enable"
4. Create service account:
   - IAM → Service Accounts → "Create Service Account"
   - Name: "news-monitor"
   - Skip optional steps, click "Create and Continue"
   - Go to Keys tab → "Add Key" → "Create new key"
   - Select JSON, download

**Keep the JSON file safe!**

### Step 2: Create Google Doc

1. Go to [Google Drive](https://drive.google.com/)
2. Create a new document
3. Share it:
   - Click "Share"
   - Paste the service account email from the JSON file (`client_email` field)
   - Grant "Editor" access
4. Copy Doc ID from URL: `docs.google.com/document/d/{DOC_ID}/edit`

### Step 3: Update Configuration

Edit `config/config.yaml`:

```yaml
google_doc_id: "YOUR_DOC_ID_HERE"  # Paste Doc ID from step 2
```

### Step 4: Set Up Secrets (Local Testing)

Create a `.env` file in the repo root (not committed):

```bash
OPENAI_API_KEY=sk-...your-openai-key...
GOOGLE_SERVICE_ACCOUNT_JSON={...paste entire JSON file contents...}
```

Then load it before running:

```bash
# On macOS/Linux:
export $(cat .env | xargs)

# On Windows PowerShell:
$env:OPENAI_API_KEY = "sk-..."
$env:GOOGLE_SERVICE_ACCOUNT_JSON = "{...}"
```

### Step 5: Run Full Pipeline

```bash
python -m news_monitor run --max-items 5
```

This will:
- Discover articles
- Process and deduplicate them
- Call OpenAI API to analyze them (~$0.01–0.05)
- Update your Google Doc
- Commit state files to local git (if in a repo)

Check your Google Doc — you should see "Latest Updates" with new events!

### Step 6: Set Up GitHub Actions (Optional)

To run automatically on schedule:

1. Push your repo to GitHub
2. Go to **Settings** → **Secrets and variables** → **Actions**
3. Add secrets:
   - `OPENAI_API_KEY`: Your OpenAI key
   - `GOOGLE_SERVICE_ACCOUNT_JSON`: Entire JSON file contents (as multiline secret)
   - `OPENAI_MODEL` (optional): e.g., `gpt-4o-mini` (default)

4. Check `.github/workflows/news.yml` to adjust schedule times
5. Commit and push

Workflow runs at (UTC):
- 12:00 AM
- 5:00 AM
- 12:00 PM
- 8:00 PM

## Common Issues

### "Module not found" errors

```bash
pip install -r requirements.txt
```

### "No such file: config/config.yaml"

The file is included in the repo. If missing, recreate it from the template in the README.

### "Permission denied" on Google Doc

1. Check Doc ID in `config/config.yaml`
2. Verify you shared the Doc with the service account email
3. Verify Google Docs API is enabled in Google Cloud

### "OPENAI_API_KEY not set"

For dry-run: Not needed
For full pipeline: Set environment variable
For GitHub Actions: Add as secret

### "Connection timeout" fetching articles

Normal for slow networks. Retries are built in. Check logs for `MAX_RETRIES`.

## Next Steps

1. **Customize queries**: Edit `rss_queries` in `config/config.yaml`
2. **Adjust schedule**: Edit cron times in `.github/workflows/news.yml`
3. **Run tests**: `pip install pytest && pytest`
4. **Monitor logs**: Check GitHub Actions run logs for debugging

## Documentation

- **README.md**: Full documentation and troubleshooting
- **config/config.yaml**: Detailed comments on every setting
- **verify_setup.py**: Check installation completeness

## Support

Run with verbose logging:

```bash
python -m news_monitor run --verbose
```

This outputs DEBUG-level logs for troubleshooting.

---

**You're all set!** The system is fully functional and ready to discover news about Ayar Labs and optical interconnect technologies.
