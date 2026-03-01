"""Event deduplication and clustering logic."""

import hashlib
import logging
from typing import Optional, Set
from .text_utils import tokenize_title, jaccard_similarity, shared_keywords, extract_entities_from_text

logger = logging.getLogger(__name__)


def compute_event_signature(title: str, entities: Set[str]) -> dict:
    """
    Compute signature fields for event matching.

    Args:
        title: Event title
        entities: Set of entities (companies) mentioned

    Returns:
        Dict with normalized_title_tokens and entity_set
    """
    return {
        "normalized_title_tokens": tokenize_title(title),
        "entity_set": entities,
    }


def compute_event_id(title: str, entities: Set[str]) -> str:
    """
    Compute stable event ID from title and entities.

    Args:
        title: Event title
        entities: Set of entities

    Returns:
        SHA256-based event ID
    """
    normalized = title.lower().strip()
    entities_str = "|".join(sorted(entities))
    combined = f"{normalized}::{entities_str}"
    return hashlib.sha256(combined.encode()).hexdigest()


class EventDeduplicator:
    """Deduplicates and clusters articles into events."""

    def __init__(
        self,
        existing_events: list[dict],
        watchlist_companies: Set[str],
        technical_keywords: Set[str],
        jaccard_threshold: float = 0.5,
    ):
        """
        Initialize deduplicator.

        Args:
            existing_events: List of existing event dicts from events.json
            watchlist_companies: Set of company names
            technical_keywords: Set of technical keywords
            jaccard_threshold: Minimum Jaccard similarity for title match
        """
        self.existing_events = existing_events
        self.watchlist_companies = watchlist_companies
        self.technical_keywords = technical_keywords
        self.jaccard_threshold = jaccard_threshold

    def find_matching_events(
        self,
        new_title: str,
        snippet: str,
    ) -> list[dict]:
        """
        Find candidate existing events that might match a new article.

        Uses two strategies:
        1. Primary: Jaccard similarity on title tokens >= threshold AND entity overlap >= 1
        2. Secondary: entity_set overlap == 100% AND titles share >= 1 technical keyword

        Args:
            new_title: Title of new article
            snippet: Snippet/content of article

        Returns:
            List of candidate event dicts
        """
        new_tokens = tokenize_title(new_title)
        new_entities = extract_entities_from_text(
            f"{new_title} {snippet}", self.watchlist_companies
        )

        candidates = []

        for event in self.existing_events:
            existing_tokens = set(event.get("signature", {}).get("normalized_title_tokens", []))
            existing_entities = set(event.get("signature", {}).get("entity_set", []))

            # Primary match: Jaccard + entity overlap
            if existing_tokens and new_tokens:
                jaccard = jaccard_similarity(new_tokens, existing_tokens)
                entity_overlap = len(new_entities & existing_entities)

                if jaccard >= self.jaccard_threshold and entity_overlap >= 1:
                    candidates.append(event)
                    logger.debug(
                        f"Primary match for '{new_title[:50]}': "
                        f"Jaccard={jaccard:.2f}, entities={entity_overlap}"
                    )
                    continue

            # Secondary match: Full entity overlap + shared technical keywords
            if (existing_entities and new_entities and
                existing_entities == new_entities):
                shared_kw = shared_keywords(
                    event.get("canonical_title", ""),
                    new_title,
                    self.technical_keywords
                )
                if shared_kw >= 1:
                    candidates.append(event)
                    logger.debug(
                        f"Secondary match for '{new_title[:50]}': "
                        f"entities={existing_entities}, shared_keywords={shared_kw}"
                    )

        return candidates

    def create_event(
        self,
        title: str,
        snippet: str,
        url: str,
        source: str,
        published_at: Optional[str] = None,
    ) -> dict:
        """
        Create a new event from an article.

        Args:
            title: Article title
            snippet: Article content snippet
            url: Article URL
            source: Source name
            published_at: Published timestamp if available

        Returns:
            New event dict (without LLM analysis yet)
        """
        entities = extract_entities_from_text(f"{title} {snippet}", self.watchlist_companies)
        event_id = compute_event_id(title, entities)

        return {
            "event_id": event_id,
            "canonical_title": title,
            "summary_bullets": [],
            "why_it_matters": [],
            "entities": list(entities),
            "topics": [],
            "importance_score": 0,
            "signature": compute_event_signature(title, entities),
            "sources": [
                {
                    "url": url,
                    "source_name": source,
                    "title": title,
                    "published_at": published_at,
                    "retrieved_at": None,  # Will be set by fetcher
                }
            ],
            "created_at": None,  # Will be set by state
            "updated_at": None,  # Will be set by state
        }

    def add_source_to_event(
        self,
        event: dict,
        url: str,
        source: str,
        title: str,
        published_at: Optional[str] = None,
        retrieved_at: Optional[str] = None,
    ) -> dict:
        """Add a source to an existing event."""
        event["sources"].append({
            "url": url,
            "source_name": source,
            "title": title,
            "published_at": published_at,
            "retrieved_at": retrieved_at,
        })
        return event
