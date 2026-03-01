"""Relevance filtering for article candidates."""

import logging
from typing import Set
from .text_utils import count_keyword_matches, extract_entities_from_text

logger = logging.getLogger(__name__)


class RelevanceFilter:
    """Filters articles based on keyword and company matches."""

    def __init__(
        self,
        watchlist_companies: Set[str],
        technical_keywords: Set[str],
        min_keyword_hits: int = 2,
        min_company_hits: int = 1,
    ):
        """
        Initialize filter with configuration.

        Args:
            watchlist_companies: Set of company names to watch
            technical_keywords: Set of technical keywords
            min_keyword_hits: Minimum keyword matches required (if no company match)
            min_company_hits: Minimum company matches required
        """
        self.watchlist_companies = watchlist_companies
        self.technical_keywords = technical_keywords
        self.min_keyword_hits = min_keyword_hits
        self.min_company_hits = min_company_hits

    def is_relevant(self, title: str, snippet: str) -> bool:
        """
        Determine if article is relevant based on keywords and companies.

        Returns True if:
        - Contains at least 1 company watchlist term, OR
        - Contains at least min_keyword_hits technical keywords
        """
        text_combined = f"{title} {snippet}".lower()

        # Check for company matches
        company_matches = extract_entities_from_text(text_combined, self.watchlist_companies)
        if len(company_matches) >= self.min_company_hits:
            logger.debug(f"Article relevant: matched companies {company_matches}")
            return True

        # Check for keyword matches
        keyword_hits = count_keyword_matches(text_combined, self.technical_keywords)
        if keyword_hits >= self.min_keyword_hits:
            logger.debug(f"Article relevant: {keyword_hits} keyword hits")
            return True

        logger.debug(f"Article not relevant: {keyword_hits} keywords, 0 companies")
        return False
