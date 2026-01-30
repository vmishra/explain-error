"""LLM-based error analysis using Gemini 3 Flash."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from google import genai
from google.genai import types

from .parser import ParsedError, summarize_for_prompt


@dataclass
class AnalysisResult:
    """Result of error analysis."""
    explanation: str  # Plain-English explanation
    root_cause: str  # Likely root cause
    suggested_fixes: list[str]  # Ordered by likelihood
    references: list[str]  # Helpful references
    confidence: str  # "high", "medium", "low"
    raw_response: str = ""  # Full LLM response for debugging


# Load prompt templates
PROMPTS_DIR = Path(__file__).parent / "prompts"


def load_prompt(name: str) -> str:
    """Load a prompt template by name."""
    path = PROMPTS_DIR / f"{name}.txt"
    if path.exists():
        return path.read_text()
    return ""


def build_analysis_prompt(
    error_content: str,
    parsed: ParsedError,
    language: str,
    concise: bool = False
) -> str:
    """
    Build the prompt for LLM analysis.

    Args:
        error_content: Raw or summarized error content
        parsed: Parsed error structure
        language: Detected language
        concise: Whether to use concise mode

    Returns:
        Complete prompt string
    """
    # Load base prompt
    base_prompt = load_prompt("generic")
    if not base_prompt:
        base_prompt = get_default_prompt()

    # Load language-specific additions
    lang_prompt = load_prompt(language)

    # Load concise modifier
    concise_prompt = load_prompt("concise") if concise else ""

    # Build the error summary
    error_summary = summarize_for_prompt(error_content, parsed)

    # Construct full prompt
    prompt_parts = [base_prompt]

    if lang_prompt:
        prompt_parts.append(f"\n\nLanguage-specific context ({language}):\n{lang_prompt}")

    if concise_prompt:
        prompt_parts.append(f"\n\n{concise_prompt}")

    prompt_parts.append(f"\n\n---\n\nError to analyze:\n\n```\n{error_summary}\n```")

    return "\n".join(prompt_parts)


def get_default_prompt() -> str:
    """Return the default analysis prompt."""
    return """You are a senior software engineer helping debug an error. Analyze the following error/stack trace and provide:

1. **Plain-English Explanation**: What happened, in simple human language. Be direct.

2. **Likely Root Cause**: The most probable cause based strictly on the error content. Do not guess wildly. If information is missing, say so explicitly.

3. **Suggested Fixes**: Concrete, actionable steps ordered by likelihood. Be specific.

4. **Helpful References**: Relevant documentation or common issue patterns (generic references only, no uncertain URLs).

IMPORTANT RULES:
- Never hallucinate or invent stack frames that don't exist in the input
- Use phrases like "Based on the log, it appears..." or "A common cause of this error is..."
- If you're uncertain, express that uncertainty clearly
- Focus on the FIRST actionable issue
- Avoid generic advice like "check your configuration" unless that's genuinely the issue

Format your response with clear headers for each section."""


def analyze_error(
    content: str,
    parsed: ParsedError,
    language: str,
    concise: bool = False,
    api_key: Optional[str] = None
) -> AnalysisResult:
    """
    Analyze error content using Gemini 3 Flash.

    Args:
        content: Raw error content
        parsed: Parsed error structure
        language: Detected language
        concise: Use concise mode
        api_key: Optional API key (defaults to GEMINI_API_KEY env var)

    Returns:
        AnalysisResult with structured analysis

    Raises:
        ValueError: If no API key available
        RuntimeError: If LLM call fails
    """
    # Get API key
    key = api_key or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise ValueError(
            "No Gemini API key found. Set GEMINI_API_KEY environment variable "
            "or pass --api-key flag."
        )

    # Build prompt
    prompt = build_analysis_prompt(content, parsed, language, concise)

    # Call Gemini
    try:
        client = genai.Client(api_key=key)

        model = "gemini-3-flash-preview"
        contents = [
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=prompt)],
            ),
        ]

        generate_content_config = types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(
                thinking_level="HIGH",
            ),
        )

        # Use non-streaming for simpler parsing
        response = client.models.generate_content(
            model=model,
            contents=contents,
            config=generate_content_config,
        )

        raw_response = response.text

    except Exception as e:
        raise RuntimeError(f"LLM analysis failed: {e}")

    # Parse the response into structured sections
    return parse_llm_response(raw_response)


def parse_llm_response(response: str) -> AnalysisResult:
    """
    Parse LLM response into structured AnalysisResult.

    Handles various formatting styles from the LLM.
    """
    # Default values
    explanation = ""
    root_cause = ""
    fixes: list[str] = []
    references: list[str] = []

    lines = response.split('\n')
    current_section = None
    current_content: list[str] = []

    section_markers = {
        'explanation': ['plain-english', 'explanation', 'what happened', 'summary'],
        'root_cause': ['root cause', 'likely cause', 'probable cause', 'cause'],
        'fixes': ['suggested fix', 'fix', 'solution', 'how to fix', 'resolution'],
        'references': ['reference', 'documentation', 'helpful', 'resource', 'see also'],
    }

    def save_section():
        nonlocal explanation, root_cause, fixes, references
        if current_section and current_content:
            content = '\n'.join(current_content).strip()
            if current_section == 'explanation':
                explanation = content
            elif current_section == 'root_cause':
                root_cause = content
            elif current_section == 'fixes':
                # Parse as list items
                fixes = parse_list_items(content)
            elif current_section == 'references':
                references = parse_list_items(content)

    for line in lines:
        line_lower = line.lower().strip()

        # Check if this is a section header
        new_section = None
        for section, markers in section_markers.items():
            if any(marker in line_lower for marker in markers):
                # Looks like a header (has ** or # or ends with :)
                if '**' in line or line.startswith('#') or line_lower.endswith(':'):
                    new_section = section
                    break

        if new_section:
            save_section()
            current_section = new_section
            current_content = []
        elif current_section:
            current_content.append(line)

    # Save the last section
    save_section()

    # If parsing failed, use the whole response as explanation
    if not explanation and not root_cause:
        explanation = response.strip()

    # Determine confidence based on language used
    confidence = "medium"
    certainty_markers = ["definitely", "certainly", "clearly", "obviously"]
    uncertainty_markers = ["might", "could", "possibly", "unclear", "uncertain", "appears"]

    response_lower = response.lower()
    if any(marker in response_lower for marker in certainty_markers):
        confidence = "high"
    if any(marker in response_lower for marker in uncertainty_markers):
        confidence = "low" if confidence == "medium" else "medium"

    return AnalysisResult(
        explanation=explanation,
        root_cause=root_cause,
        suggested_fixes=fixes,
        references=references,
        confidence=confidence,
        raw_response=response
    )


def parse_list_items(content: str) -> list[str]:
    """Parse content into list items."""
    items = []
    lines = content.split('\n')

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        # Remove common list prefixes
        for prefix in ['- ', '* ', '• ', '→ ']:
            if stripped.startswith(prefix):
                stripped = stripped[len(prefix):]
                break

        # Remove numbered prefixes like "1. ", "1) "
        if len(stripped) > 2 and stripped[0].isdigit():
            if stripped[1] in '.):' or (stripped[1].isdigit() and stripped[2] in '.)'):
                idx = stripped.find(' ')
                if idx > 0:
                    stripped = stripped[idx + 1:]

        if stripped:
            items.append(stripped)

    return items
