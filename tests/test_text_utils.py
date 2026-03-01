"""Unit tests for text processing and matching."""

import pytest
from news_monitor.text_utils import (
    normalize_title, tokenize_title, jaccard_similarity, count_keyword_matches,
    extract_entities_from_text, shared_keywords
)


class TestTitleNormalization:
    """Tests for title normalization."""

    def test_normalize_lowercase(self):
        assert normalize_title("HELLO World") == "hello world"

    def test_normalize_whitespace(self):
        assert normalize_title("  hello  world  ") == "hello  world"


class TestTokenization:
    """Tests for title tokenization."""

    def test_tokenize_removes_stopwords(self):
        tokens = tokenize_title("The quick brown fox")
        assert "the" not in tokens
        assert "quick" in tokens

    def test_tokenize_removes_short_tokens(self):
        tokens = tokenize_title("a very important news")
        assert "a" not in tokens
        assert "very" in tokens

    def test_tokenize_removes_punctuation(self):
        tokens = tokenize_title("Hello, World!")
        assert "hello," not in tokens
        assert "hello" in tokens


class TestJaccard:
    """Tests for Jaccard similarity."""

    def test_identical_sets(self):
        assert jaccard_similarity({"a", "b"}, {"a", "b"}) == 1.0

    def test_disjoint_sets(self):
        assert jaccard_similarity({"a"}, {"b"}) == 0.0

    def test_partial_overlap(self):
        sim = jaccard_similarity({"a", "b"}, {"b", "c"})
        assert 0 < sim < 1

    def test_empty_sets(self):
        assert jaccard_similarity(set(), set()) == 1.0
        assert jaccard_similarity({"a"}, set()) == 0.0


class TestKeywordMatching:
    """Tests for keyword matching."""

    def test_count_keywords(self):
        keywords = {"cpo", "optical", "photonic"}
        text = "cpo and optical interconnect technology"
        assert count_keyword_matches(text, keywords) == 2

    def test_case_insensitive(self):
        keywords = {"CPO"}
        text = "cpo technology"
        assert count_keyword_matches(text, keywords) == 1

    def test_no_keywords(self):
        keywords = {"cpo", "optical"}
        text = "other technology news"
        assert count_keyword_matches(text, keywords) == 0


class TestEntityExtraction:
    """Tests for entity extraction."""

    def test_extract_entities(self):
        watchlist = {"Ayar Labs", "Broadcom", "NVIDIA"}
        text = "Ayar Labs partners with NVIDIA on optical interconnect"
        entities = extract_entities_from_text(text, watchlist)
        assert "Ayar Labs" in entities or "ayar labs" in [e.lower() for e in entities]

    def test_case_insensitive_extraction(self):
        watchlist = {"Ayar Labs"}
        text = "ayar labs announces new product"
        entities = extract_entities_from_text(text, watchlist)
        assert len(entities) > 0


class TestSharedKeywords:
    """Tests for shared keyword detection."""

    def test_shared_keywords(self):
        keywords = {"cpo", "optical", "interconnect"}
        title_a = "CPO technology breakthrough"
        title_b = "Optical interconnect advances"
        shared = shared_keywords(title_a, title_b, keywords)
        assert shared >= 1

    def test_no_shared_keywords(self):
        keywords = {"cpo", "optical"}
        title_a = "CPO technology breakthrough"
        title_b = "Power consumption news"
        shared = shared_keywords(title_a, title_b, keywords)
        assert shared == 0
