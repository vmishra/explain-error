"""Output formatting using Rich."""

from typing import Optional

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text

from .analyzer import AnalysisResult
from .detector import DetectionResult, get_language_display_name


def format_output(
    analysis: AnalysisResult,
    detection: DetectionResult,
    format_type: str = "text",
    concise: bool = False,
    console: Optional[Console] = None
) -> str:
    """
    Format analysis result for output.

    Args:
        analysis: The analysis result
        detection: Language detection result
        format_type: "text" or "markdown"
        concise: Use concise formatting
        console: Optional Rich console for text output

    Returns:
        Formatted string (for markdown) or empty string (for text, printed directly)
    """
    if format_type == "markdown":
        return format_markdown(analysis, detection, concise)
    else:
        return format_text(analysis, detection, concise, console)


def format_text(
    analysis: AnalysisResult,
    detection: DetectionResult,
    concise: bool = False,
    console: Optional[Console] = None
) -> str:
    """Format output as rich terminal text."""
    if console is None:
        console = Console()

    # Header with detected language
    lang_name = get_language_display_name(detection.language)
    if detection.runtime:
        lang_name += f" ({detection.runtime})"

    header_text = f"Error Analysis"
    if detection.language != "unknown":
        header_text += f" [{lang_name}]"

    console.print()
    console.print(Panel(
        Text(header_text, style="bold white"),
        style="blue",
        expand=False
    ))
    console.print()

    # 1. Plain-English Explanation
    if analysis.explanation:
        console.print(Text("What Happened", style="bold cyan"))
        console.print()
        for line in analysis.explanation.split('\n'):
            if line.strip():
                console.print(f"  {line.strip()}")
        console.print()

    # 2. Root Cause
    if analysis.root_cause:
        console.print(Text("Likely Root Cause", style="bold yellow"))
        console.print()
        for line in analysis.root_cause.split('\n'):
            if line.strip():
                console.print(f"  {line.strip()}")
        console.print()

    # 3. Suggested Fixes
    if analysis.suggested_fixes:
        console.print(Text("Suggested Fixes", style="bold green"))
        console.print()
        for i, fix in enumerate(analysis.suggested_fixes, 1):
            if concise and i > 3:
                remaining = len(analysis.suggested_fixes) - 3
                console.print(f"  ... and {remaining} more suggestions")
                break
            console.print(f"  {i}. {fix}")
        console.print()

    # 4. References (skip in concise mode if empty or minimal)
    if analysis.references and not (concise and len(analysis.references) <= 1):
        console.print(Text("Helpful References", style="bold magenta"))
        console.print()
        for ref in analysis.references:
            console.print(f"  - {ref}")
        console.print()

    # Confidence indicator
    confidence_colors = {
        "high": "green",
        "medium": "yellow",
        "low": "red"
    }
    confidence_style = confidence_colors.get(analysis.confidence, "white")
    console.print(
        Text(f"Confidence: {analysis.confidence}", style=f"dim {confidence_style}")
    )
    console.print()

    return ""


def format_markdown(
    analysis: AnalysisResult,
    detection: DetectionResult,
    concise: bool = False
) -> str:
    """Format output as Markdown."""
    lines = []

    # Header
    lang_name = get_language_display_name(detection.language)
    if detection.runtime:
        lang_name += f" ({detection.runtime})"

    lines.append("# Error Analysis")
    if detection.language != "unknown":
        lines.append(f"\n**Detected Language:** {lang_name}")
    lines.append("")

    # 1. Explanation
    if analysis.explanation:
        lines.append("## What Happened")
        lines.append("")
        lines.append(analysis.explanation)
        lines.append("")

    # 2. Root Cause
    if analysis.root_cause:
        lines.append("## Likely Root Cause")
        lines.append("")
        lines.append(analysis.root_cause)
        lines.append("")

    # 3. Fixes
    if analysis.suggested_fixes:
        lines.append("## Suggested Fixes")
        lines.append("")
        fixes_to_show = analysis.suggested_fixes[:3] if concise else analysis.suggested_fixes
        for i, fix in enumerate(fixes_to_show, 1):
            lines.append(f"{i}. {fix}")
        if concise and len(analysis.suggested_fixes) > 3:
            lines.append(f"\n*...and {len(analysis.suggested_fixes) - 3} more suggestions*")
        lines.append("")

    # 4. References
    if analysis.references and not (concise and len(analysis.references) <= 1):
        lines.append("## Helpful References")
        lines.append("")
        for ref in analysis.references:
            lines.append(f"- {ref}")
        lines.append("")

    # Confidence
    lines.append(f"---\n*Confidence: {analysis.confidence}*")

    return "\n".join(lines)


def print_error(message: str, console: Optional[Console] = None):
    """Print an error message."""
    if console is None:
        console = Console(stderr=True)
    console.print(f"[red]Error:[/red] {message}")


def print_warning(message: str, console: Optional[Console] = None):
    """Print a warning message."""
    if console is None:
        console = Console(stderr=True)
    console.print(f"[yellow]Warning:[/yellow] {message}")
