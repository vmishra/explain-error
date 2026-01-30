"""CLI entrypoint for explain-error."""

import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from . import __version__
from .analyzer import analyze_error
from .detector import detect_language
from .formatter import format_output, print_error, print_warning
from .parser import parse_error
from .reader import read_input

app = typer.Typer(
    name="explain-error",
    help="Turn stack traces into plain English.",
    add_completion=False,
    no_args_is_help=False,
)

console = Console()


@app.command()
def main(
    file: Optional[Path] = typer.Argument(
        None,
        help="Path to error log file. If not provided, reads from stdin.",
        exists=False,  # We handle existence check ourselves for better error messages
    ),
    lang: str = typer.Option(
        "auto",
        "--lang", "-l",
        help="Language hint: auto, python, js, java, go, rust, ruby, php",
    ),
    concise: bool = typer.Option(
        False,
        "--concise", "-c",
        help="Output concise analysis (fewer details).",
    ),
    format: str = typer.Option(
        "text",
        "--format", "-f",
        help="Output format: text, markdown",
    ),
    api_key: Optional[str] = typer.Option(
        None,
        "--api-key", "-k",
        help="Gemini API key (defaults to GEMINI_API_KEY env var).",
        envvar="GEMINI_API_KEY",
    ),
    version: bool = typer.Option(
        False,
        "--version", "-v",
        help="Show version and exit.",
    ),
    debug: bool = typer.Option(
        False,
        "--debug",
        help="Show debug information.",
        hidden=True,
    ),
):
    """
    Analyze error logs and stack traces.

    Examples:

        explain-error error.log

        cat error.log | explain-error

        explain-error crash.log --lang python --concise
    """
    # Handle version flag
    if version:
        console.print(f"explain-error {__version__}")
        raise typer.Exit()

    # Validate format option
    if format not in ("text", "markdown"):
        print_error(f"Invalid format '{format}'. Use 'text' or 'markdown'.")
        raise typer.Exit(1)

    # Read input
    try:
        if file is None and sys.stdin.isatty():
            # No file and no piped input - show help
            console.print("Usage: explain-error [FILE] [OPTIONS]")
            console.print()
            console.print("Provide a file path or pipe content to stdin.")
            console.print("Run 'explain-error --help' for more options.")
            raise typer.Exit(1)

        content = read_input(file)
    except FileNotFoundError as e:
        print_error(str(e))
        raise typer.Exit(1)
    except ValueError as e:
        print_error(str(e))
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Failed to read input: {e}")
        raise typer.Exit(1)

    if not content.strip():
        print_error("Input is empty.")
        raise typer.Exit(1)

    # Detect language
    detection = detect_language(content, hint=lang if lang != "auto" else None)

    if debug:
        console.print(f"[dim]Detected: {detection.language} "
                      f"(confidence: {detection.confidence:.2f})[/dim]")
        if detection.runtime:
            console.print(f"[dim]Runtime: {detection.runtime}[/dim]")

    # Warn if detection confidence is low
    if detection.confidence < 0.3 and lang == "auto":
        print_warning(
            f"Language detection confidence is low ({detection.confidence:.0%}). "
            "Consider using --lang to specify the language."
        )

    # Parse error
    parsed = parse_error(content, detection.language)

    if debug:
        console.print(f"[dim]Error type: {parsed.error_type}[/dim]")
        console.print(f"[dim]Stack frames: {len(parsed.stack_frames)}[/dim]")

    # Analyze with LLM
    try:
        with console.status("[bold blue]Analyzing error...[/bold blue]"):
            analysis = analyze_error(
                content=content,
                parsed=parsed,
                language=detection.language,
                concise=concise,
                api_key=api_key,
            )
    except ValueError as e:
        # Missing API key
        print_error(str(e))
        raise typer.Exit(1)
    except RuntimeError as e:
        print_error(str(e))
        raise typer.Exit(1)
    except Exception as e:
        print_error(f"Analysis failed: {e}")
        if debug:
            import traceback
            traceback.print_exc()
        raise typer.Exit(1)

    # Format and output
    output = format_output(
        analysis=analysis,
        detection=detection,
        format_type=format,
        concise=concise,
        console=console if format == "text" else None,
    )

    # For markdown format, print the raw output
    if format == "markdown":
        console.print(output)


def run():
    """Entry point for the CLI."""
    app()


if __name__ == "__main__":
    run()
