"""Google Docs API integration for updating living document."""

import logging
import json
from typing import Optional
from google.oauth2 import service_account
from googleapiclient.discovery import build
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/documents"]

BEGIN_MARKER = "<!-- BEGIN AUTO NEWS -->"
END_MARKER = "<!-- END AUTO NEWS -->"


class GoogleDocsClient:
    """Client for updating Google Docs with generated content."""

    def __init__(self, service_account_json: Optional[str] = None):
        """
        Initialize Google Docs client.

        Args:
            service_account_json: JSON string containing service account credentials
        """
        self.service = None
        if not service_account_json:
            logger.warning("No service account JSON provided; Google Docs client disabled")
            return

        try:
            creds_dict = json.loads(service_account_json)
            self.credentials = service_account.Credentials.from_service_account_info(
                creds_dict, scopes=SCOPES
            )
            self.service = build("docs", "v1", credentials=self.credentials)
            logger.info("Google Docs client initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Google Docs client: {e}")
            self.service = None

    def fetch_document(self, doc_id: str) -> Optional[dict]:
        """Fetch document metadata and content."""
        if not self.service:
            logger.error("Google Docs service not initialized")
            return None

        try:
            doc = self.service.documents().get(documentId=doc_id).execute()
            return doc
        except Exception as e:
            logger.error(f"Error fetching document {doc_id}: {e}")
            return None

    def find_marker_indices(self, doc: dict) -> tuple[Optional[int], Optional[int]]:
        """
        Find BEGIN and END marker positions in document.

        Returns:
            Tuple of (begin_index, end_index) or (None, None) if not found
        """
        text = self._extract_plain_text(doc)

        begin_idx = text.find(BEGIN_MARKER)
        end_idx = text.find(END_MARKER)

        if begin_idx == -1 or end_idx == -1:
            logger.warning("Markers not found in document")
            return None, None

        # end_idx is the start of the end marker; we want the position after the marker
        end_idx = end_idx + len(END_MARKER)

        return begin_idx, end_idx

    def _extract_plain_text(self, doc: dict) -> str:
        """Extract all plain text from document."""
        text = ""
        if "body" in doc and "content" in doc["body"]:
            for element in doc["body"]["content"]:
                if "paragraph" in element:
                    for item in element["paragraph"].get("elements", []):
                        if "textRun" in item:
                            text += item["textRun"].get("content", "")
                elif "table" in element:
                    # Skip tables for simplicity
                    pass
        return text

    def generate_content_block(
        self,
        events: list[dict],
        max_events: int = 50,
        timezone_display: str = "America/Los_Angeles",
    ) -> str:
        """
        Generate the content block between markers.

        Args:
            events: List of events (should be pre-sorted by updated_at desc)
            max_events: Maximum events to include
            timezone_display: Timezone for displaying timestamps

        Returns:
            Generated content as string
        """
        from zoneinfo import ZoneInfo

        # Sort by updated_at descending and limit
        sorted_events = sorted(
            events, key=lambda e: e.get("updated_at", ""), reverse=True
        )[:max_events]

        lines = []
        lines.append(BEGIN_MARKER)
        lines.append("")
        lines.append("# Latest Updates")
        lines.append("")
        lines.append(f"Last updated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
        lines.append("")

        for event in sorted_events:
            lines.append(f"## {event.get('canonical_title', 'Untitled')}")
            lines.append("")

            # Importance and topics
            score = event.get("importance_score", 0)
            topics = event.get("topics", [])
            entities = event.get("entities", [])

            if topics:
                lines.append(f"**Topics:** {', '.join(topics)}")

            if entities:
                lines.append(f"**Companies:** {', '.join(entities)}")

            if score:
                lines.append(f"**Importance:** {score}/100")

            lines.append("")

            # Summary
            summary_bullets = event.get("summary_bullets", [])
            if summary_bullets:
                for bullet in summary_bullets:
                    lines.append(f"- {bullet}")
                lines.append("")

            # Why it matters
            why_matters = event.get("why_it_matters", [])
            if why_matters:
                lines.append("**Why it matters:**")
                for item in why_matters:
                    lines.append(f"- {item}")
                lines.append("")

            # Sources
            sources = event.get("sources", [])
            if sources:
                lines.append("**Sources:**")
                for source in sources:
                    url = source.get("url", "#")
                    source_name = source.get("source_name", "Unknown")
                    pub_date = source.get("published_at", "")
                    lines.append(f"- [{source_name}]({url})")
                    if pub_date:
                        lines.append(f"  (Published: {pub_date})")
                lines.append("")

            lines.append("---")
            lines.append("")

        lines.append(END_MARKER)
        return "\n".join(lines)

    def update_document(
        self,
        doc_id: str,
        events: list[dict],
        max_events: int = 50,
        timezone_display: str = "America/Los_Angeles",
    ) -> bool:
        """
        Update document with new content block.

        Args:
            doc_id: Google Doc ID
            events: List of events to include
            max_events: Max events to show
            timezone_display: Timezone for display

        Returns:
            True on success, False on failure
        """
        if not self.service:
            logger.error("Google Docs service not initialized")
            return False

        try:
            # Fetch current document
            doc = self.fetch_document(doc_id)
            if not doc:
                return False

            # Find markers
            begin_idx, end_idx = self.find_marker_indices(doc)

            # Generate new content
            new_content = self.generate_content_block(events, max_events, timezone_display)

            # Prepare batch update
            requests = []

            if begin_idx is not None and end_idx is not None:
                # Replace content between markers
                logger.info(f"Replacing content between markers (idx {begin_idx}-{end_idx})")

                # Delete old content (excluding markers)
                delete_start = begin_idx + len(BEGIN_MARKER)
                requests.append({
                    "deleteContentRange": {
                        "range": {
                            "startIndex": delete_start,
                            "endIndex": end_idx - len(END_MARKER),
                        }
                    }
                })

                # Insert new content
                requests.append({
                    "insertText": {
                        "text": new_content[len(BEGIN_MARKER):-len(END_MARKER)],
                        "location": {"index": begin_idx + len(BEGIN_MARKER)},
                    }
                })
            else:
                # Markers not found: append new block
                logger.warning("Markers not found in doc — appending new block")
                requests.append({
                    "insertText": {
                        "text": "\n\n" + new_content,
                        "location": {"index": 1},  # Append at end
                    }
                })

            # Execute batch update
            if requests:
                self.service.documents().batchUpdate(
                    documentId=doc_id,
                    body={"requests": requests}
                ).execute()

                logger.info(f"Successfully updated document {doc_id}")
                return True

        except Exception as e:
            logger.error(f"Error updating document {doc_id}: {e}")
            return False

        return False
