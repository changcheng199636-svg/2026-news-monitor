"""News discovery module using RSS feeds."""

import logging
from typing import Optional
from urllib.parse import quote
import feedparser

logger = logging.getLogger(__name__)


class RSSDiscovery:
    """Discovers news articles via RSS feeds."""

    def __init__(self, user_agent: str = "NewsMonitorBot/1.0"):
        """Initialize RSS discovery with user agent."""
        self.user_agent = user_agent
        feedparser.USER_AGENT = user_agent

    def build_google_news_url(self, query: str) -> str:
        """
        Build Google News RSS URL for a given query.

        Args:
            query: Search query string

        Returns:
            Full Google News RSS URL
        """
        encoded_query = quote(query)
        return f"https://news.google.com/rss/search?q={encoded_query}&hl=en-US&gl=US&ceid=US:en"

    def fetch_rss(self, rss_url: str, timeout: int = 20) -> Optional[dict]:
        """
        Fetch and parse RSS feed.

        Args:
            rss_url: URL to RSS feed
            timeout: Request timeout in seconds

        Returns:
            Parsed feed dict from feedparser, or None on error
        """
        try:
            logger.debug(f"Fetching RSS from: {rss_url}")
            # feedparser handles timeout internally
            feed = feedparser.parse(rss_url)

            # Check for bozo errors (malformed feed)
            if feed.bozo:
                logger.warning(f"Bozo error parsing {rss_url}: {feed.bozo_exception}")

            return feed
        except Exception as e:
            logger.error(f"Error fetching RSS {rss_url}: {e}")
            return None

    def extract_articles(self, feed: dict, max_items: int = 30) -> list[dict]:
        """
        Extract articles from parsed RSS feed.

        Args:
            feed: Parsed feed from feedparser
            max_items: Maximum articles to extract

        Returns:
            List of article dicts with keys: url, title, published (ISO timestamp), source
        """
        articles = []

        if not feed or not hasattr(feed, "entries"):
            logger.warning("Feed has no entries")
            return articles

        for entry in feed.entries[:max_items]:
            try:
                # Get URL (prefer link, fallback to id)
                url = entry.get("link") or entry.get("id")
                if not url:
                    logger.debug("Skipping entry with no URL")
                    continue

                title = entry.get("title", "")
                if not title:
                    logger.debug("Skipping entry with no title")
                    continue

                # Extract published time if available
                published = None
                if hasattr(entry, "published_parsed") and entry.published_parsed:
                    from email.utils import formatdate
                    from datetime import datetime
                    try:
                        dt = datetime(*entry.published_parsed[:6])
                        published = dt.isoformat() + "Z"
                    except Exception:
                        pass

                # Get source name
                source_name = "RSS"
                if hasattr(feed, "feed") and hasattr(feed.feed, "title"):
                    source_name = feed.feed.title

                articles.append({
                    "url": url,
                    "title": title,
                    "published": published,
                    "source": source_name,
                })

            except Exception as e:
                logger.error(f"Error extracting article from entry: {e}")
                continue

        logger.info(f"Extracted {len(articles)} articles from feed")
        return articles

    def discover(
        self,
        queries: list[str],
        rss_feeds: list[str] | None = None,
        max_items_per_source: int = 30,
    ) -> list[dict]:
        """
        Discover articles from Google News RSS and custom RSS feeds.

        Args:
            queries: List of search queries for Google News RSS
            rss_feeds: List of custom RSS feed URLs
            max_items_per_source: Max articles per RSS source

        Returns:
            List of discovered articles
        """
        all_articles = []

        # Fetch from Google News RSS searches
        for query in queries:
            url = self.build_google_news_url(query)
            feed = self.fetch_rss(url)
            if feed:
                articles = self.extract_articles(feed, max_items_per_source)
                all_articles.extend(articles)

        # Fetch from custom RSS feeds
        if rss_feeds:
            for feed_url in rss_feeds:
                feed = self.fetch_rss(feed_url)
                if feed:
                    articles = self.extract_articles(feed, max_items_per_source)
                    all_articles.extend(articles)

        logger.info(f"Discovered {len(all_articles)} total articles")
        return all_articles
