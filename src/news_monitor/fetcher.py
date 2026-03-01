"""Article fetching and content extraction."""

import logging
import requests
from typing import Optional
from datetime import datetime, timezone
import trafilatura

logger = logging.getLogger(__name__)

# Browser-like user agent
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

TIMEOUT = 20
MAX_RETRIES = 2


class ArticleFetcher:
    """Fetches and extracts article content."""

    def __init__(self, timeout: int = TIMEOUT, max_retries: int = MAX_RETRIES):
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})

    def fetch_url(self, url: str) -> Optional[tuple[str, str]]:
        """
        Fetch HTML from URL.

        Args:
            url: URL to fetch

        Returns:
            Tuple of (final_url, html_content) or None on error
        """
        for attempt in range(self.max_retries):
            try:
                logger.debug(f"Fetching URL (attempt {attempt + 1}): {url}")
                response = self.session.get(
                    url,
                    timeout=self.timeout,
                    allow_redirects=True,
                    verify=True
                )
                response.raise_for_status()

                return response.url, response.text
            except requests.exceptions.Timeout:
                logger.warning(f"Timeout fetching {url}")
                if attempt == self.max_retries - 1:
                    return None
            except requests.exceptions.HTTPError as e:
                if response.status_code in [429, 503, 504]:
                    logger.warning(f"Transient HTTP error {response.status_code} for {url}")
                    if attempt < self.max_retries - 1:
                        continue
                logger.error(f"HTTP error {response.status_code} for {url}: {e}")
                return None
            except requests.exceptions.RequestException as e:
                logger.error(f"Request error for {url}: {e}")
                return None

        return None

    def extract_text(
        self,
        html: str,
        url: str,
        favor_recall: bool = False
    ) -> Optional[str]:
        """
        Extract main text from HTML using trafilatura.

        Args:
            html: HTML content
            url: Original URL (for context)
            favor_recall: If True, use favor_recall=True for extraction

        Returns:
            Extracted text or None
        """
        try:
            logger.debug(f"Extracting text from {url}")
            text = trafilatura.extract(
                html,
                output_format="txt",
                favor_recall=favor_recall,
                include_comments=False
            )
            return text
        except Exception as e:
            logger.error(f"Error extracting text from {url}: {e}")
            return None

    def fetch_and_extract(self, url: str) -> Optional[dict]:
        """
        Fetch URL and extract article content.

        Args:
            url: URL to fetch

        Returns:
            Dict with keys: final_url, title, snippet, retrieved_at
            or None if fetch/extraction fails
        """
        fetch_result = self.fetch_url(url)
        if not fetch_result:
            logger.warning(f"Failed to fetch {url}")
            return None

        final_url, html = fetch_result

        # Try extraction with normal settings first
        text = self.extract_text(html, url, favor_recall=False)

        # Fallback to favor_recall if no text
        if not text or len(text.strip()) < 50:
            logger.debug(f"Retrying extraction with favor_recall for {url}")
            text = self.extract_text(html, url, favor_recall=True)

        if not text:
            logger.warning(f"Failed to extract text from {url}")
            return None

        # Create snippet (truncate to limit)
        snippet = text.strip()
        max_snippet_len = 4000  # Will be configurable
        if len(snippet) > max_snippet_len:
            snippet = snippet[:max_snippet_len]

        return {
            "final_url": final_url,
            "snippet": snippet,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
        }
