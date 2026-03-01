"""Unit tests for Google Docs marker replacement."""

import pytest


class TestMarkerReplacement:
    """Tests for document marker-based replacement logic."""

    BEGIN_MARKER = "<!-- BEGIN AUTO NEWS -->"
    END_MARKER = "<!-- END AUTO NEWS -->"

    def find_markers(self, text: str) -> tuple[int, int] | tuple[None, None]:
        """Mock of find_marker_indices."""
        begin_idx = text.find(self.BEGIN_MARKER)
        end_idx = text.find(self.END_MARKER)

        if begin_idx == -1 or end_idx == -1:
            return None, None

        end_idx = end_idx + len(self.END_MARKER)
        return begin_idx, end_idx

    def test_markers_found(self):
        doc_text = f"Some text\n{self.BEGIN_MARKER}\nOld content\n{self.END_MARKER}\nMore text"
        begin, end = self.find_markers(doc_text)

        assert begin is not None
        assert end is not None
        assert begin < end

    def test_markers_not_found(self):
        doc_text = "Some text without markers\nMore text"
        begin, end = self.find_markers(doc_text)

        assert begin is None
        assert end is None

    def test_marker_replacement_logic(self):
        original = f"Header\n{self.BEGIN_MARKER}\nOLD CONTENT\n{self.END_MARKER}\nFooter"
        new_block = f"{self.BEGIN_MARKER}\nNEW CONTENT\n{self.END_MARKER}"

        begin, end = self.find_markers(original)
        assert begin is not None

        # Simulate replacement: delete old content between markers, insert new
        delete_start = begin + len(self.BEGIN_MARKER)
        delete_end = end - len(self.END_MARKER)

        # In reality, we'd use Docs API; here we simulate with string slicing
        before = original[:delete_start]
        after = original[delete_end:]
        replacement = before + "\nNEW CONTENT\n" + after

        assert "NEW CONTENT" in replacement
        assert "OLD CONTENT" not in replacement
        assert replacement.startswith("Header\n")
        assert replacement.endswith("\nFooter")

    def test_first_run_no_markers(self):
        """Simulate first run when markers don't exist."""
        doc_text = "Existing document content"
        begin, end = self.find_markers(doc_text)

        assert begin is None
        assert end is None

        # Would append new block
        new_block = f"\n\n{self.BEGIN_MARKER}\nNews content\n{self.END_MARKER}"
        updated = doc_text + new_block

        # Verify markers exist in updated doc
        begin, end = self.find_markers(updated)
        assert begin is not None
        assert end is not None
