"""LLM abstraction layer for article analysis."""

import json
import logging
from typing import Optional
from openai import OpenAI, APIError

logger = logging.getLogger(__name__)


class LLMClient:
    """Client for LLM-based article analysis."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """
        Initialize LLM client.

        Args:
            api_key: OpenAI API key (defaults to OPENAI_API_KEY env var)
            model: Model name (defaults to OPENAI_MODEL env var or gpt-4o-mini)
        """
        import os
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")

        if not self.api_key:
            logger.warning("OPENAI_API_KEY not set; LLM analysis will fail")

        self.client = OpenAI(api_key=self.api_key) if self.api_key else None

    def analyze_article(
        self,
        title: str,
        snippet: str,
        url: str,
        watchlist_companies: list[str],
    ) -> Optional[dict]:
        """
        Analyze article and extract structured information.

        Args:
            title: Article title
            snippet: Article content snippet (truncated)
            url: Article URL
            watchlist_companies: List of company names to prefer when extracting entities

        Returns:
            Structured result dict or None on error
        """
        if not self.client:
            logger.error("LLM client not initialized")
            return None

        prompt = f"""Analyze this news article and extract structured information.

ARTICLE:
Title: {title}
URL: {url}
Content: {snippet[:2000]}

Extract the following in valid JSON format (no markdown, no other text):
{{
    "canonical_event_title": "Brief, clear title for the event (10-15 words)",
    "summary_bullets": [
        "Key fact 1",
        "Key fact 2",
        "Key fact 3 (optional)"
    ],
    "why_it_matters": [
        "Why this matters to the semiconductor/optical industry",
        "Impact on AI/datacenter ecosystem"
    ],
    "entities": ["Company1", "Company2"],
    "topics": ["Select from: cpo", "optical-interconnect", "silicon-photonics", "chiplet", "ai-infrastructure", "datacenter", "acquisition", "partnership"],
    "importance_score": 50,
    "is_press_release": false
}}

Rules:
- Prefer entities from this watchlist: {', '.join(watchlist_companies[:5])}
- importance_score: 0-100, where 50 is normal news, 70+ is major announcements
- topics must be from the provided list
- Be factual; if unclear, say "not stated" rather than guessing
"""

        return self._call_llm_with_retry(prompt, "analyze_article")

    def decide_same_event(
        self,
        new_title: str,
        new_snippet: str,
        candidate_title: str,
        candidate_summary: list[str],
    ) -> Optional[dict]:
        """
        Decide if a new article matches an existing event.

        Args:
            new_title: Title of new article
            new_snippet: Content snippet of new article
            candidate_title: Title of candidate event
            candidate_summary: Summary bullets of candidate event

        Returns:
            Dict with same_event, event_id, confidence, rationale or None on error
        """
        if not self.client:
            logger.error("LLM client not initialized")
            return None

        prompt = f"""Determine if these represent the same event.

NEW ARTICLE:
Title: {new_title}
Content: {new_snippet[:1000]}

EXISTING EVENT:
Title: {candidate_title}
Summary: {' '.join(candidate_summary)}

Respond with valid JSON only (no other text, no markdown):
{{
    "same_event": true,
    "confidence": 0.95,
    "rationale": "Brief explanation"
}}

Rules:
- same_event: true/false
- confidence: 0.0-1.0 (how confident in your decision)
- If fundamentally different companies or topics, same_event=false
- If same underlying event with different news angles/sources, same_event=true
"""

        return self._call_llm_with_retry(prompt, "decide_same_event")

    def _call_llm_with_retry(
        self,
        prompt: str,
        task_name: str,
        max_retries: int = 1,
    ) -> Optional[dict]:
        """
        Call LLM with JSON parsing and retry on parse failure.

        Args:
            prompt: Prompt text
            task_name: Name of task (for logging)
            max_retries: Number of retries on parse failure

        Returns:
            Parsed JSON dict or None
        """
        for attempt in range(max_retries + 1):
            try:
                logger.debug(f"LLM call ({task_name}, attempt {attempt + 1})")

                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.2,
                    max_tokens=1000,
                )

                response_text = response.choices[0].message.content.strip()

                # Parse JSON
                result = json.loads(response_text)
                return result

            except json.JSONDecodeError as e:
                logger.error(f"JSON parse error in {task_name} (attempt {attempt + 1}): {e}")
                logger.debug(f"Response was: {response_text[:200]}")

                # Retry with explicit instruction
                if attempt < max_retries:
                    logger.info(f"Retrying {task_name} with explicit JSON instruction")
                    prompt_retry = (
                        "Return ONLY valid JSON with no other text, no markdown fences, "
                        "no commentary.\n\n" + prompt
                    )
                    # Recursive call with bumped attempt to avoid infinite loop
                    try:
                        response = self.client.chat.completions.create(
                            model=self.model,
                            messages=[{"role": "user", "content": prompt_retry}],
                            temperature=0.2,
                            max_tokens=1000,
                        )
                        response_text = response.choices[0].message.content.strip()
                        result = json.loads(response_text)
                        return result
                    except Exception as retry_error:
                        logger.error(f"Retry failed for {task_name}: {retry_error}")
                        return None

            except APIError as e:
                logger.error(f"API error in {task_name}: {e}")
                # Could implement backoff here
                return None

        return None
