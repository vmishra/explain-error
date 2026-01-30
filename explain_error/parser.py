"""Stack trace parsing and extraction."""

import re
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ParsedError:
    """Structured representation of a parsed error."""
    error_type: Optional[str] = None  # e.g., "NullPointerException"
    error_message: Optional[str] = None  # The actual error message
    stack_frames: list[str] = field(default_factory=list)  # Stack trace lines
    context_lines: list[str] = field(default_factory=list)  # Surrounding context
    raw_content: str = ""  # Original content
    language: str = "unknown"


# Frame extraction patterns by language
FRAME_PATTERNS = {
    'python': [
        r'^\s*File "(.+)", line (\d+).*$',
        r'^\s+.+$',  # Code line following File line
    ],
    'javascript': [
        r'^\s*at .+\(.+:\d+:\d+\)$',
        r'^\s*at .+$',
    ],
    'java': [
        r'^\s*at [a-zA-Z0-9_.$]+\([^)]+\)$',
        r'^\s*Caused by:.*$',
        r'^\s*\.\.\. \d+ more$',
    ],
    'go': [
        r'^.+\.go:\d+.*$',
        r'^\s+.+$',
    ],
    'rust': [
        r'^\s*\d+:.*$',
        r'^.+\.rs:\d+:\d+$',
    ],
    'ruby': [
        r'^\s*from .+\.rb:\d+.*$',
        r'^.+\.rb:\d+:in .+$',
    ],
    'php': [
        r'^#\d+ .+$',
        r'^.+\.php.*:\d+$',
    ],
}

# Error type/message patterns by language
ERROR_PATTERNS = {
    'python': [
        r'^(\w+Error|\w+Exception): (.+)$',
        r'^(\w+Error|\w+Exception)$',
    ],
    'javascript': [
        r'^(\w*Error): (.+)$',
        r'^Uncaught (\w+): (.+)$',
    ],
    'java': [
        r'^(?:Exception in thread ".+" )?([a-zA-Z0-9_.]+(?:Exception|Error)): (.+)$',
        r'^Caused by: ([a-zA-Z0-9_.]+(?:Exception|Error)): (.+)$',
        r'^([a-zA-Z0-9_.]+(?:Exception|Error))$',
    ],
    'go': [
        r'^panic: (.+)$',
        r'^fatal error: (.+)$',
    ],
    'rust': [
        r"^thread '.+' panicked at '(.+)',",
    ],
}


def parse_error(content: str, language: str = 'unknown') -> ParsedError:
    """
    Parse error content into structured components.

    Args:
        content: Raw error content
        language: Detected or specified language

    Returns:
        ParsedError with extracted components
    """
    result = ParsedError(raw_content=content, language=language)
    lines = content.splitlines()

    # Extract error type and message
    error_patterns = ERROR_PATTERNS.get(language, [])
    # Also try generic patterns
    error_patterns.extend([
        r'^(Error|ERROR): (.+)$',
        r'^(\w+Error): (.+)$',
        r'^(\w+Exception): (.+)$',
    ])

    for line in lines:
        for pattern in error_patterns:
            match = re.match(pattern, line.strip())
            if match:
                groups = match.groups()
                if len(groups) >= 2:
                    result.error_type = groups[0]
                    result.error_message = groups[1]
                elif len(groups) == 1:
                    # Could be just error type or just message
                    if 'Error' in groups[0] or 'Exception' in groups[0]:
                        result.error_type = groups[0]
                    else:
                        result.error_message = groups[0]
                break
        if result.error_type or result.error_message:
            break

    # Extract stack frames
    frame_patterns = FRAME_PATTERNS.get(language, [])
    for line in lines:
        stripped = line.rstrip()
        # Check language-specific patterns first
        for pattern in frame_patterns:
            if re.match(pattern, stripped):
                result.stack_frames.append(stripped)
                break

    # If no frames found, use generic heuristics
    if not result.stack_frames:
        result.stack_frames = extract_generic_frames(lines)

    # Extract context (first few non-frame lines that might have useful info)
    for line in lines[:20]:
        stripped = line.strip()
        if stripped and stripped not in result.stack_frames:
            if not any(stripped.startswith(f) for f in ['at ', 'File ', '  ']):
                result.context_lines.append(stripped)

    return result


def extract_generic_frames(lines: list[str]) -> list[str]:
    """
    Extract stack frames using generic patterns.

    Used when language-specific patterns don't match.
    """
    frames = []
    generic_patterns = [
        r'^\s*at\s+.+$',  # Generic "at" prefix
        r'^\s*#\d+\s+.+$',  # Numbered frames
        r'^.+:\d+:\d+',  # file:line:col format
        r'^.+:\d+\s+in\s+',  # file:line in function
        r'^\s*from\s+.+:\d+',  # from file:line
    ]

    for line in lines:
        stripped = line.rstrip()
        for pattern in generic_patterns:
            if re.match(pattern, stripped):
                frames.append(stripped)
                break

    return frames


def extract_key_information(parsed: ParsedError, max_frames: int = 15) -> str:
    """
    Extract the most relevant information for LLM analysis.

    Prioritizes:
    1. Error type and message
    2. First few stack frames (closest to error)
    3. Last few stack frames (entry point)

    Args:
        parsed: ParsedError object
        max_frames: Maximum number of frames to include

    Returns:
        Condensed error information as string
    """
    parts = []

    # Error info
    if parsed.error_type:
        error_line = parsed.error_type
        if parsed.error_message:
            error_line += f": {parsed.error_message}"
        parts.append(f"Error: {error_line}")
    elif parsed.error_message:
        parts.append(f"Error: {parsed.error_message}")

    # Context
    if parsed.context_lines:
        parts.append("\nContext:")
        for line in parsed.context_lines[:5]:
            parts.append(f"  {line}")

    # Stack frames
    if parsed.stack_frames:
        parts.append("\nStack trace:")
        frames = parsed.stack_frames

        if len(frames) <= max_frames:
            for frame in frames:
                parts.append(f"  {frame}")
        else:
            # Keep first half and last half
            half = max_frames // 2
            for frame in frames[:half]:
                parts.append(f"  {frame}")
            parts.append(f"  ... ({len(frames) - max_frames} frames omitted) ...")
            for frame in frames[-half:]:
                parts.append(f"  {frame}")

    return '\n'.join(parts)


def summarize_for_prompt(content: str, parsed: ParsedError, max_chars: int = 4000) -> str:
    """
    Create a summary suitable for LLM prompt.

    If the error is already concise, return as-is.
    Otherwise, extract and summarize key parts.
    """
    # First try to use the key information extraction
    key_info = extract_key_information(parsed)

    if len(key_info) <= max_chars:
        return key_info

    # If still too long, truncate more aggressively
    lines = key_info.splitlines()
    result = []
    char_count = 0

    for line in lines:
        if char_count + len(line) + 1 > max_chars:
            result.append("... (truncated)")
            break
        result.append(line)
        char_count += len(line) + 1

    return '\n'.join(result)
