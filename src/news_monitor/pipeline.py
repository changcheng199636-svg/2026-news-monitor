"""Main orchestration logic for news monitoring pipeline."""

import logging
from typing import Optional
from datetime import datetime, timezone

from .config import Config
from .state import SeenUrlsStore, EventsStore, url_to_hash
from .discovery import RSSDiscovery
from .fetcher import ArticleFetcher
from .filter import RelevanceFilter
from .dedup import EventDeduplicator, compute_event_id
from .llm_client import LLMClient
from .google_docs import GoogleDocsClient

logger = logging.getLogger(__name__)


class NewsMonitorPipeline:
    """Main pipeline orchestrating the news discovery and update process."""

    def __init__(self, config: Config, dry_run: bool = False):
        """
        Initialize pipeline.

        Args:
            config: Configuration object
            dry_run: If True, don't commit changes to state or Docs
        """
        self.config = config
        self.dry_run = dry_run

        # Initialize components
        self.rss_discovery = RSSDiscovery()
        self.fetcher = ArticleFetcher()
        self.llm_client = LLMClient()

        # Initialize Google Docs client only if service account is available
        service_account_json = self._get_secret("GOOGLE_SERVICE_ACCOUNT_JSON", required=False)
        self.google_docs_client = GoogleDocsClient(service_account_json)

        # Load state
        self.seen_urls_store = SeenUrlsStore()
        self.events_store = EventsStore()

        # Initialize filters
        watchlist_companies = set(config.get("watchlist_companies", []))
        technical_keywords = set(config.get("technical_keywords", []))

        self.relevance_filter = RelevanceFilter(
            watchlist_companies=watchlist_companies,
            technical_keywords=technical_keywords,
            min_keyword_hits=config.get("thresholds.min_keyword_hits", 2),
            min_company_hits=config.get("thresholds.min_company_hits", 1),
        )

        self.event_deduplicator = EventDeduplicator(
            existing_events=self.events_store.all_events(),
            watchlist_companies=watchlist_companies,
            technical_keywords=technical_keywords,
            jaccard_threshold=config.get("thresholds.jaccard_threshold", 0.5),
        )

    def _get_secret(self, key: str, required: bool = True) -> Optional[str]:
        """
        Get secret from environment variable.

        Args:
            key: Environment variable name
            required: If True, log error if not found

        Returns:
            Secret value or None
        """
        import os
        value = os.getenv(key)
        if not value and required:
            logger.error(f"Required secret {key} not found in environment")
        return value

    def discover_articles(self, max_items: Optional[int] = None) -> list[dict]:
        """
        Discover articles from RSS feeds.

        Args:
            max_items: Max items per source (overrides config if provided)

        Returns:
            List of discovered articles
        """
        if max_items is None:
            max_items = self.config.get("limits.max_rss_items_per_run", 30)

        queries = self.config.get("rss_queries", [])
        rss_feeds = self.config.get("rss_feeds", [])

        logger.info(f"Discovering articles from {len(queries)} queries + {len(rss_feeds)} feeds")

        articles = self.rss_discovery.discover(
            queries=queries,
            rss_feeds=rss_feeds,
            max_items_per_source=max_items,
        )

        return articles

    def process_articles(self, articles: list[dict]) -> list[dict]:
        """
        Process discovered articles through pipeline.

        Pipeline steps:
        1. Skip if URL already seen
        2. Fetch and extract content
        3. Check relevance
        4. Find matching events or create new
        5. Analyze with LLM if needed
        6. Update state

        Args:
            articles: List of discovered articles

        Returns:
            List of new/updated events
        """
        processed_events = []

        for article in articles:
            url = article.get("url")
            if not url:
                logger.warning("Article missing URL, skipping")
                continue

            # Check if URL already seen
            if self.seen_urls_store.is_seen(url):
                logger.debug(f"URL already seen, skipping: {url}")
                continue

            logger.info(f"Processing article: {article.get('title', 'Untitled')[:60]}")

            # Fetch and extract
            fetch_result = self.fetcher.fetch_and_extract(url)
            if not fetch_result:
                logger.warning(f"Failed to fetch/extract: {url}")
                self.seen_urls_store.mark_extraction_failed(url)
                continue

            title = article.get("title", "")
            snippet = fetch_result.get("snippet", "")
            final_url = fetch_result.get("final_url", url)

            # Check relevance
            if not self.relevance_filter.is_relevant(title, snippet):
                logger.debug(f"Article not relevant, skipping: {title[:60]}")
                self.seen_urls_store.record_url(url)
                continue

            # Find matching events
            candidates = self.event_deduplicator.find_matching_events(title, snippet)
            logger.debug(f"Found {len(candidates)} candidate events for '{title[:50]}'")

            # Handle event matching/creation
            matched_event = None

            if candidates:
                if len(candidates) == 1:
                    # Confident match, use it
                    matched_event = candidates[0]
                    logger.info(f"Single candidate match, using event {matched_event.get('event_id')[:8]}")
                else:
                    # Multiple candidates, use LLM to decide
                    decision = self.llm_client.decide_same_event(
                        title, snippet,
                        candidates[0].get("canonical_title", ""),
                        candidates[0].get("summary_bullets", []),
                    )
                    if decision and decision.get("same_event"):
                        matched_event = candidates[0]
                        logger.info(
                            f"LLM matched to event {matched_event.get('event_id')[:8]} "
                            f"(confidence {decision.get('confidence', 0):.2f})"
                        )

            # Create new event if no match
            if not matched_event:
                matched_event = self.event_deduplicator.create_event(
                    title=title,
                    snippet=snippet,
                    url=final_url,
                    source=article.get("source", "RSS"),
                    published_at=article.get("published"),
                )
                logger.info(f"Created new event {matched_event.get('event_id')[:8]}")
            else:
                # Add source to existing event
                self.event_deduplicator.add_source_to_event(
                    matched_event,
                    url=final_url,
                    source=article.get("source", "RSS"),
                    title=title,
                    published_at=article.get("published"),
                    retrieved_at=fetch_result.get("retrieved_at"),
                )

            # Analyze with LLM if event is new or needs update
            if not matched_event.get("summary_bullets"):
                analysis = self.llm_client.analyze_article(
                    title, snippet, final_url,
                    watchlist_companies=self.config.get("watchlist_companies", []),
                )

                if analysis:
                    matched_event["canonical_title"] = analysis.get(
                        "canonical_event_title", title
                    )
                    matched_event["summary_bullets"] = analysis.get("summary_bullets", [])
                    matched_event["why_it_matters"] = analysis.get("why_it_matters", [])
                    matched_event["entities"] = list(set(
                        matched_event.get("entities", []) +
                        analysis.get("entities", [])
                    ))
                    matched_event["topics"] = list(set(
                        matched_event.get("topics", []) +
                        analysis.get("topics", [])
                    ))
                    matched_event["importance_score"] = analysis.get("importance_score", 0)
                    logger.info(f"LLM analysis complete for event {matched_event.get('event_id')[:8]}")
                else:
                    logger.warning(f"LLM analysis failed, recording as analysis_failed")
                    self.seen_urls_store.mark_analysis_failed(url)

            # Record URL as seen
            self.seen_urls_store.record_url(url)

            # Save event to state
            if not self.dry_run:
                self.events_store.add_or_update_event(matched_event)
                processed_events.append(matched_event)
            else:
                logger.info(f"[DRY RUN] Would save event {matched_event.get('event_id')[:8]}")

        return processed_events

    def update_google_docs(self) -> bool:
        """
        Update Google Doc with latest events.

        Returns:
            True if successful or dry_run is True
        """
        if self.dry_run:
            logger.info("[DRY RUN] Would update Google Doc")
            return True

        if not self.google_docs_client:
            logger.error("Google Docs client not initialized; skipping update")
            return False

        doc_id = self.config.get("google_doc_id")
        if not doc_id:
            logger.error("google_doc_id not configured")
            return False

        max_events = self.config.get("limits.max_events_in_doc", 50)
        timezone_display = self.config.get("timezone_display", "America/Los_Angeles")

        events = self.events_store.get_recent_events(max_events)
        return self.google_docs_client.update_document(
            doc_id, events, max_events, timezone_display
        )

    def run(self, max_items: Optional[int] = None) -> bool:
        """
        Run the complete pipeline.

        Args:
            max_items: Override max items per source

        Returns:
            True if successful
        """
        logger.info("=" * 60)
        logger.info("Starting news monitor pipeline")
        logger.info(f"Dry run: {self.dry_run}")

        try:
            # Discover
            articles = self.discover_articles(max_items)
            logger.info(f"Discovered {len(articles)} articles")

            if not articles:
                logger.info("No articles discovered, exiting")
                return True

            # Process
            events = self.process_articles(articles)
            logger.info(f"Processed {len(events)} events")

            # Update Docs
            if events:
                self.update_google_docs()

            logger.info("Pipeline complete")
            return True

        except Exception as e:
            logger.error(f"Pipeline error: {e}", exc_info=True)
            return False
