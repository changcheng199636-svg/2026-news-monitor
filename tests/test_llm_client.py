"""Unit tests for LLM client and JSON parsing resilience."""

import json
import pytest
from unittest.mock import Mock, patch, MagicMock
from news_monitor.llm_client import LLMClient


class TestLLMClient:
    """Tests for LLM client."""

    def test_llm_client_initialization(self):
        """Test LLM client initializes with API key."""
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'test-key'}):
            client = LLMClient(api_key='test-key')
            assert client.api_key == 'test-key'
            assert client.client is not None

    def test_llm_client_default_model(self):
        """Test LLM client defaults to gpt-4o-mini."""
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'test-key'}):
            client = LLMClient(api_key='test-key')
            assert client.model == 'gpt-4o-mini'

    def test_llm_client_custom_model(self):
        """Test LLM client accepts custom model."""
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'test-key'}):
            client = LLMClient(api_key='test-key', model='gpt-4')
            assert client.model == 'gpt-4'

    def test_llm_client_no_api_key(self):
        """Test LLM client handles missing API key."""
        with patch.dict('os.environ', {}, clear=True):
            client = LLMClient()
            assert client.api_key is None
            assert client.client is None

    @patch('news_monitor.llm_client.OpenAI')
    def test_analyze_article_success(self, mock_openai_class):
        """Test successful article analysis."""
        # Mock OpenAI client
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client

        # Mock response with valid JSON
        response_dict = {
            "canonical_event_title": "Test Event",
            "summary_bullets": ["Fact 1", "Fact 2"],
            "why_it_matters": ["Impact 1"],
            "entities": ["TestCorp"],
            "topics": ["cpo"],
            "importance_score": 75,
            "is_press_release": False,
        }

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(
            content=json.dumps(response_dict)
        ))]
        mock_client.chat.completions.create.return_value = mock_response

        # Test
        client = LLMClient(api_key='test-key')
        result = client.analyze_article(
            title="Test Article",
            snippet="Test content",
            url="http://example.com",
            watchlist_companies=["TestCorp"]
        )

        assert result is not None
        assert result["canonical_event_title"] == "Test Event"
        assert result["importance_score"] == 75

    @patch('news_monitor.llm_client.OpenAI')
    def test_analyze_article_json_parse_failure_then_recovery(self, mock_openai_class):
        """Test that JSON parse failure triggers retry with explicit instruction."""
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client

        valid_json = json.dumps({
            "canonical_event_title": "Recovered Event",
            "summary_bullets": ["Fact 1"],
            "why_it_matters": ["Impact"],
            "entities": ["Corp"],
            "topics": ["cpo"],
            "importance_score": 50,
            "is_press_release": False,
        })

        # First call returns bad JSON, second returns valid JSON
        mock_response_bad = MagicMock()
        mock_response_bad.choices = [MagicMock(message=MagicMock(
            content='Not valid JSON {foo: bar}'
        ))]

        mock_response_good = MagicMock()
        mock_response_good.choices = [MagicMock(message=MagicMock(
            content=valid_json
        ))]

        mock_client.chat.completions.create.side_effect = [
            mock_response_bad, mock_response_good
        ]

        client = LLMClient(api_key='test-key')
        result = client.analyze_article(
            title="Test",
            snippet="Content",
            url="http://example.com",
            watchlist_companies=[]
        )

        # Should recover and return parsed result from second call
        assert result is not None
        assert result["canonical_event_title"] == "Recovered Event"

        # Verify retry was called
        assert mock_client.chat.completions.create.call_count == 2

    @patch('news_monitor.llm_client.OpenAI')
    def test_analyze_article_persistent_json_failure(self, mock_openai_class):
        """Test that persistent JSON parse failure returns None."""
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client

        # Both calls return invalid JSON
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(
            content='Still invalid JSON'
        ))]

        mock_client.chat.completions.create.return_value = mock_response

        client = LLMClient(api_key='test-key')
        result = client.analyze_article(
            title="Test",
            snippet="Content",
            url="http://example.com",
            watchlist_companies=[]
        )

        # Should return None on persistent failure
        assert result is None

    @patch('news_monitor.llm_client.OpenAI')
    def test_decide_same_event_success(self, mock_openai_class):
        """Test successful event matching decision."""
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client

        decision_dict = {
            "same_event": True,
            "confidence": 0.95,
            "rationale": "Both about optical interconnect from same company",
        }

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(
            content=json.dumps(decision_dict)
        ))]
        mock_client.chat.completions.create.return_value = mock_response

        client = LLMClient(api_key='test-key')
        result = client.decide_same_event(
            new_title="Ayar Labs CPO announcement",
            new_snippet="New technology",
            candidate_title="Ayar Labs optical breakthrough",
            candidate_summary=["Key point 1"],
        )

        assert result is not None
        assert result["same_event"] is True
        assert result["confidence"] == 0.95
