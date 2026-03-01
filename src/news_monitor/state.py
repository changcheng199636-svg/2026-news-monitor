"""State persistence utilities for tracking seen URLs and events."""

import json
import hashlib
from pathlib import Path
from typing import Any, Dict, Optional
from datetime import datetime, timedelta, timezone
import logging

logger = logging.getLogger(__name__)


def get_data_dir() -> Path:
    """Get the data directory path."""
    repo_root = Path(__file__).parent.parent.parent
    data_dir = repo_root / "data"
    data_dir.mkdir(exist_ok=True)
    return data_dir


def url_to_hash(url: str) -> str:
    """Hash a URL using SHA256 for use as a dictionary key."""
    return hashlib.sha256(url.encode()).hexdigest()


class SeenUrlsStore:
    """Manages the seen_urls.json state file."""

    def __init__(self):
        self.filepath = get_data_dir() / "seen_urls.json"
        self._data = self._load()

    def _load(self) -> Dict[str, Dict[str, Any]]:
        """Load seen_urls.json, creating empty dict if it doesn't exist."""
        if self.filepath.exists():
            try:
                with open(self.filepath, "r") as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Failed to load seen_urls.json: {e}")
                return {}
        return {}

    def _save(self):
        """Save current state to disk."""
        try:
            with open(self.filepath, "w") as f:
                json.dump(self._data, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save seen_urls.json: {e}")

    def is_seen(self, url: str) -> bool:
        """Check if a URL has been seen before."""
        url_hash = url_to_hash(url)
        return url_hash in self._data

    def record_url(
        self,
        url: str,
        extraction_failed: bool = False,
        analysis_failed: bool = False,
    ):
        """Record a URL as seen."""
        url_hash = url_to_hash(url)
        now = datetime.now(timezone.utc).isoformat()

        if url_hash not in self._data:
            self._data[url_hash] = {
                "url": url,
                "first_seen": now,
                "last_checked": now,
                "extraction_failed": extraction_failed,
                "analysis_failed": analysis_failed,
            }
        else:
            self._data[url_hash]["last_checked"] = now
            self._data[url_hash]["extraction_failed"] = extraction_failed
            self._data[url_hash]["analysis_failed"] = analysis_failed

        self._save()

    def mark_extraction_failed(self, url: str):
        """Mark a URL as having extraction failure."""
        self.record_url(url, extraction_failed=True)

    def mark_analysis_failed(self, url: str):
        """Mark a URL as having analysis failure."""
        self.record_url(url, analysis_failed=True)

    def compact_old_entries(self, days: int = 180):
        """Remove entries older than specified days (for maintenance)."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        cutoff_iso = cutoff.isoformat()

        removed = 0
        to_remove = [
            url_hash
            for url_hash, data in self._data.items()
            if data.get("last_checked", "") < cutoff_iso
        ]

        for url_hash in to_remove:
            del self._data[url_hash]
            removed += 1

        if removed > 0:
            self._save()
            logger.info(f"Compacted {removed} old seen_urls entries")

        return removed


class EventsStore:
    """Manages the events.json state file."""

    def __init__(self):
        self.filepath = get_data_dir() / "events.json"
        self._events = self._load()

    def _load(self) -> list[Dict[str, Any]]:
        """Load events.json, creating empty list if it doesn't exist."""
        if self.filepath.exists():
            try:
                with open(self.filepath, "r") as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Failed to load events.json: {e}")
                return []
        return []

    def _save(self):
        """Save current state to disk."""
        try:
            with open(self.filepath, "w") as f:
                json.dump(self._events, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save events.json: {e}")

    def all_events(self) -> list[Dict[str, Any]]:
        """Get all events."""
        return self._events

    def find_event_by_id(self, event_id: str) -> Optional[Dict[str, Any]]:
        """Find an event by ID."""
        for event in self._events:
            if event.get("event_id") == event_id:
                return event
        return None

    def add_or_update_event(self, event: Dict[str, Any]):
        """Add a new event or update an existing one by event_id."""
        event_id = event.get("event_id")
        if not event_id:
            raise ValueError("Event must have an event_id")

        existing = self.find_event_by_id(event_id)
        if existing:
            # Update existing event
            existing.update(event)
            existing["updated_at"] = datetime.now(timezone.utc).isoformat()
        else:
            # Add new event
            if "created_at" not in event:
                event["created_at"] = datetime.now(timezone.utc).isoformat()
            if "updated_at" not in event:
                event["updated_at"] = event["created_at"]
            self._events.append(event)

        self._save()

    def remove_event(self, event_id: str) -> bool:
        """Remove an event by ID. Returns True if removed."""
        initial_len = len(self._events)
        self._events = [e for e in self._events if e.get("event_id") != event_id]
        if len(self._events) < initial_len:
            self._save()
            return True
        return False

    def get_recent_events(self, limit: int = 50) -> list[Dict[str, Any]]:
        """Get most recent events (sorted by updated_at descending)."""
        sorted_events = sorted(
            self._events, key=lambda e: e.get("updated_at", ""), reverse=True
        )
        return sorted_events[:limit]
