"""Unit tests for configuration parsing."""

import pytest
import tempfile
import yaml
from pathlib import Path
from news_monitor.config import Config


class TestConfigLoading:
    """Tests for configuration loading."""

    @pytest.fixture
    def temp_config(self):
        """Create a temporary config file for testing."""
        config_dict = {
            "rss_queries": ["Ayar Labs", "CPO"],
            "rss_feeds": ["http://example.com/feed"],
            "watchlist_companies": ["Ayar Labs", "Broadcom"],
            "technical_keywords": ["cpo", "optical"],
            "thresholds": {
                "jaccard_threshold": 0.5,
                "min_keyword_hits": 2,
            },
            "limits": {
                "max_rss_items_per_run": 50,
            },
            "google_doc_id": "test_doc_123",
            "timezone_display": "America/Los_Angeles",
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump(config_dict, f)
            temp_path = f.name

        yield temp_path

        # Cleanup
        Path(temp_path).unlink()

    def test_load_config(self, temp_config):
        config = Config(temp_config)
        assert config.get("rss_queries") == ["Ayar Labs", "CPO"]

    def test_get_nested_value(self, temp_config):
        config = Config(temp_config)
        assert config.get("thresholds.jaccard_threshold") == 0.5

    def test_get_with_default(self, temp_config):
        config = Config(temp_config)
        assert config.get("nonexistent.key", "default") == "default"

    def test_raw_access(self, temp_config):
        config = Config(temp_config)
        raw = config.raw
        assert "rss_queries" in raw

    def test_missing_config_file(self):
        with pytest.raises(FileNotFoundError):
            Config("/nonexistent/path/config.yaml")
