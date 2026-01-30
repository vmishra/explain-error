"""File and stdin input handling with safe truncation."""

import sys
from pathlib import Path
from typing import Optional

# Maximum lines to process (prevents memory issues with huge logs)
MAX_LINES = 2000
# Lines to preserve from start (usually contains the error message)
HEAD_PRESERVE = 500
# Lines to preserve from end (usually contains the immediate cause)
TAIL_PRESERVE = 500


def read_input(file_path: Optional[Path] = None) -> str:
    """
    Read error content from file or stdin.

    Args:
        file_path: Path to log file, or None to read from stdin

    Returns:
        The error content as a string, safely truncated if too large

    Raises:
        FileNotFoundError: If file doesn't exist
        PermissionError: If file can't be read
    """
    if file_path is None:
        # Reading from stdin (piped input)
        if sys.stdin.isatty():
            raise ValueError("No input provided. Pipe content or provide a file path.")
        content = sys.stdin.read()
    else:
        # Reading from file
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        if not path.is_file():
            raise ValueError(f"Not a file: {file_path}")

        # Check file extension (allow common log extensions)
        valid_extensions = {'.log', '.txt', '.out', '.err', '.trace', ''}
        if path.suffix.lower() not in valid_extensions:
            # Still allow, but this is a soft warning scenario
            pass

        content = path.read_text(encoding='utf-8', errors='replace')

    return truncate_safely(content)


def truncate_safely(content: str) -> str:
    """
    Truncate large logs while preserving important parts.

    Strategy:
    - Keep first HEAD_PRESERVE lines (error messages usually at top)
    - Keep last TAIL_PRESERVE lines (immediate cause usually at bottom)
    - Insert truncation marker in middle

    Args:
        content: Raw log content

    Returns:
        Truncated content with marker if truncation occurred
    """
    lines = content.splitlines()

    if len(lines) <= MAX_LINES:
        return content

    # Preserve head and tail
    head = lines[:HEAD_PRESERVE]
    tail = lines[-TAIL_PRESERVE:]

    truncated_count = len(lines) - HEAD_PRESERVE - TAIL_PRESERVE
    marker = f"\n... [{truncated_count} lines truncated for analysis] ...\n"

    return '\n'.join(head) + marker + '\n'.join(tail)


def estimate_tokens(content: str) -> int:
    """
    Rough estimate of token count for LLM context management.

    Uses simple heuristic: ~4 characters per token on average.
    """
    return len(content) // 4
