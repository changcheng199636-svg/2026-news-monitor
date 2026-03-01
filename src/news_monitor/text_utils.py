"""Text processing and normalization utilities."""

import re
import string
from typing import Set, Tuple


STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
    "being", "have", "has", "had", "do", "does", "did", "will", "would",
    "should", "could", "may", "might", "must", "can", "as", "if", "that",
    "this", "these", "those", "which", "who", "what", "when", "where", "why",
    "how", "all", "each", "every", "both", "few", "more", "most", "other",
    "some", "such", "no", "nor", "not", "only", "own", "same", "so", "than",
    "too", "very", "also", "am", "your", "his", "her", "its", "our", "their"
}

TECHNICAL_KEYWORDS = {
    "cpo", "co-packaged", "optical", "interconnect", "silicon", "photonics",
    "photonic", "optics", "chiplet", "interposer", "packaging", "oif",
    "802.3", "serdes", "micro-ring", "laser", "io", "ai", "datacenter",
    "news", "announcement", "launch", "product", "breakthrough", "technology",
    "first", "new", "next-gen", "ultra-high", "performance"
}


def normalize_title(title: str) -> str:
    """Normalize title for comparison (lowercase, strip whitespace)."""
    return title.strip().lower()


def tokenize_title(title: str) -> Set[str]:
    """
    Tokenize title into meaningful tokens:
    - lowercase
    - remove punctuation
    - split on whitespace
    - filter stopwords
    - remove short tokens (len < 2)
    """
    normalized = normalize_title(title)
    # Remove punctuation
    normalized = normalized.translate(str.maketrans("", "", string.punctuation))
    # Split and filter
    tokens = {
        token for token in normalized.split()
        if token and len(token) >= 2 and token not in STOPWORDS
    }
    return tokens


def jaccard_similarity(set_a: Set[str], set_b: Set[str]) -> float:
    """Calculate Jaccard similarity between two sets."""
    if not set_a and not set_b:
        return 1.0
    if not set_a or not set_b:
        return 0.0
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return intersection / union if union > 0 else 0.0


def count_keyword_matches(text: str, keywords: Set[str]) -> int:
    """Count how many keywords appear in text (case-insensitive)."""
    text_lower = text.lower()
    count = 0
    for keyword in keywords:
        if keyword.lower() in text_lower:
            count += 1
    return count


def extract_entities_from_text(text: str, watchlist: Set[str]) -> Set[str]:
    """Extract entities from text that match watchlist (case-insensitive)."""
    text_lower = text.lower()
    matches = set()
    for entity in watchlist:
        if entity.lower() in text_lower:
            matches.add(entity)
    return matches


def shared_keywords(title_a: str, title_b: str, keywords: Set[str]) -> int:
    """Count shared technical keywords between two titles."""
    text_a = title_a.lower()
    text_b = title_b.lower()
    shared = 0
    for keyword in keywords:
        kw_lower = keyword.lower()
        if kw_lower in text_a and kw_lower in text_b:
            shared += 1
    return shared
