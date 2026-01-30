"""Tests for input reading functionality."""

import pytest
from pathlib import Path
import tempfile

from explain_error.reader import read_input, truncate_safely, estimate_tokens


class TestReadInput:
    """Test file and stdin reading."""

    def test_read_file(self, tmp_path):
        """Test reading from a file."""
        test_file = tmp_path / "error.log"
        test_file.write_text("Test error content")

        content = read_input(test_file)
        assert content == "Test error content"

    def test_read_nonexistent_file(self):
        """Test that missing files raise FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            read_input(Path("/nonexistent/file.log"))

    def test_read_directory_fails(self, tmp_path):
        """Test that directories raise ValueError."""
        with pytest.raises(ValueError):
            read_input(tmp_path)


class TestTruncateSafely:
    """Test safe truncation of large logs."""

    def test_small_content_unchanged(self):
        content = "Small content\nwith few lines"
        result = truncate_safely(content)
        assert result == content

    def test_large_content_truncated(self):
        """Test that large logs are truncated with marker."""
        lines = [f"Line {i}" for i in range(3000)]
        content = "\n".join(lines)

        result = truncate_safely(content)
        assert "truncated for analysis" in result
        assert len(result.splitlines()) < len(lines)

    def test_preserves_head_and_tail(self):
        """Test that truncation preserves start and end."""
        lines = [f"Line {i}" for i in range(3000)]
        content = "\n".join(lines)

        result = truncate_safely(content)
        # First line should be preserved
        assert "Line 0" in result
        # Last line should be preserved
        assert "Line 2999" in result


class TestEstimateTokens:
    """Test token estimation."""

    def test_estimate_tokens(self):
        content = "This is a test string with some words"
        tokens = estimate_tokens(content)
        # Roughly 4 chars per token
        assert 5 <= tokens <= 15
