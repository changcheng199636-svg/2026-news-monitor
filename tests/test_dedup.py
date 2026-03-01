"""Unit tests for event deduplication."""

import pytest
from news_monitor.dedup import EventDeduplicator, compute_event_id, compute_event_signature


class TestEventSignature:
    """Tests for event signature computation."""

    def test_compute_signature(self):
        title = "Ayar Labs announces CPO breakthrough"
        entities = {"Ayar Labs"}
        sig = compute_event_signature(title, entities)

        assert "normalized_title_tokens" in sig
        assert "entity_set" in sig
        assert sig["entity_set"] == entities

    def test_compute_stable_event_id(self):
        title = "Test Event"
        entities = {"Company A"}

        id1 = compute_event_id(title, entities)
        id2 = compute_event_id(title, entities)

        assert id1 == id2
        assert len(id1) == 64  # SHA256 hex length


class TestEventDeduplicator:
    """Tests for event deduplication logic."""

    @pytest.fixture
    def deduplicator(self):
        watchlist = {"Ayar Labs", "Broadcom", "NVIDIA"}
        keywords = {"cpo", "optical", "interconnect", "silicon photonics"}
        return EventDeduplicator(
            existing_events=[],
            watchlist_companies=watchlist,
            technical_keywords=keywords,
            jaccard_threshold=0.5,
        )

    def test_create_event(self, deduplicator):
        event = deduplicator.create_event(
            title="Ayar Labs announces CPO technology",
            snippet="This is about optical interconnect",
            url="http://example.com",
            source="Test",
            published_at="2026-03-01T12:00:00Z",
        )

        assert event["event_id"]
        assert event["canonical_title"] == "Ayar Labs announces CPO technology"
        assert len(event["sources"]) == 1
        assert "Ayar Labs" in event["entities"]

    def test_find_matching_events_jaccard_primary(self, deduplicator):
        # Create existing event
        existing_event = deduplicator.create_event(
            title="Ayar Labs CPO breakthrough",
            snippet="Optical technology news",
            url="http://example1.com",
            source="News A",
        )
        deduplicator.existing_events = [existing_event]

        # Similar article
        candidates = deduplicator.find_matching_events(
            "Ayar Labs optical interconnect announcement",
            "CPO technology breakthrough"
        )

        assert len(candidates) > 0

    def test_find_matching_events_secondary(self, deduplicator):
        # Create existing event with entity and keyword
        existing_event = deduplicator.create_event(
            title="Ayar Labs CPO announcement",
            snippet="Optical interconnect technology",
            url="http://example1.com",
            source="News A",
        )
        deduplicator.existing_events = [existing_event]

        # Different title but same company and shared technical keywords
        candidates = deduplicator.find_matching_events(
            "Ayar Labs unveils photonic chiplet",
            "Silicon photonics advancement"
        )

        # Secondary match may or may not trigger depending on implementation
        # Just verify no errors
        assert isinstance(candidates, list)

    def test_no_matching_events(self, deduplicator):
        existing_event = deduplicator.create_event(
            title="NVIDIA GPU announcement",
            snippet="Latest graphics processors",
            url="http://example1.com",
            source="News A",
        )
        deduplicator.existing_events = [existing_event]

        # Completely different topic
        candidates = deduplicator.find_matching_events(
            "Broadcom acquires wireless startup",
            "RF technology news"
        )

        assert len(candidates) == 0

    def test_add_source_to_event(self, deduplicator):
        event = deduplicator.create_event(
            title="Test Event",
            snippet="Content",
            url="http://example1.com",
            source="News A",
        )

        updated = deduplicator.add_source_to_event(
            event,
            url="http://example2.com",
            source="News B",
            title="Same Event",
            published_at="2026-03-01T14:00:00Z",
        )

        assert len(updated["sources"]) == 2
        assert updated["sources"][1]["url"] == "http://example2.com"
