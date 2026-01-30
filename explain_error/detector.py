"""Language and runtime detection from error content."""

import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class DetectionResult:
    """Result of language/runtime detection."""
    language: str  # Primary language detected
    runtime: Optional[str] = None  # Optional runtime info (e.g., "node", "docker")
    confidence: float = 0.0  # 0.0 to 1.0


# Detection patterns: (regex, language, runtime, weight)
DETECTION_PATTERNS = [
    # Python
    (r'Traceback \(most recent call last\)', 'python', None, 1.0),
    (r'File ".*\.py", line \d+', 'python', None, 0.9),
    (r'^\s*raise \w+Error', 'python', None, 0.7),
    (r'ModuleNotFoundError|ImportError.*No module', 'python', None, 0.8),
    (r'TypeError|ValueError|KeyError|AttributeError', 'python', None, 0.5),

    # JavaScript / Node.js
    (r'at .*\(.*\.js:\d+:\d+\)', 'javascript', 'node', 0.9),
    (r'at .*\(.*\.ts:\d+:\d+\)', 'javascript', 'node', 0.9),
    (r'ReferenceError|TypeError.*undefined', 'javascript', None, 0.6),
    (r'SyntaxError: Unexpected token', 'javascript', None, 0.8),
    (r'Error: Cannot find module', 'javascript', 'node', 0.9),
    (r'UnhandledPromiseRejection', 'javascript', 'node', 0.9),
    (r'ENOENT|ECONNREFUSED|ETIMEDOUT', 'javascript', 'node', 0.7),

    # Java / JVM
    (r'at [a-zA-Z0-9_.]+\([A-Za-z0-9_]+\.java:\d+\)', 'java', 'jvm', 0.95),
    (r'Exception in thread ".*"', 'java', 'jvm', 0.9),
    (r'Caused by: [a-zA-Z0-9_.]+Exception', 'java', 'jvm', 0.85),
    (r'java\.lang\.\w+Exception', 'java', 'jvm', 0.9),
    (r'NullPointerException|ClassNotFoundException', 'java', 'jvm', 0.85),
    (r'at sun\.|at java\.|at javax\.', 'java', 'jvm', 0.8),

    # Go
    (r'panic: ', 'go', None, 0.9),
    (r'goroutine \d+ \[', 'go', None, 0.95),
    (r'\.go:\d+', 'go', None, 0.7),
    (r'runtime error:', 'go', None, 0.8),

    # Rust
    (r"thread '.*' panicked at", 'rust', None, 0.95),
    (r'\.rs:\d+:\d+', 'rust', None, 0.7),
    (r'note: run with `RUST_BACKTRACE=1`', 'rust', None, 0.9),

    # C/C++
    (r'Segmentation fault', 'c', None, 0.6),
    (r'core dumped', 'c', None, 0.5),
    (r'#\d+\s+0x[0-9a-f]+\s+in\s+\w+', 'c', 'gdb', 0.8),

    # Ruby
    (r'\.rb:\d+:in `', 'ruby', None, 0.9),
    (r'from .*\.rb:\d+', 'ruby', None, 0.8),

    # PHP
    (r'PHP Fatal error:', 'php', None, 0.95),
    (r'\.php on line \d+', 'php', None, 0.9),
    (r'Stack trace:.*#\d+ ', 'php', None, 0.7),

    # Docker
    (r'docker:', 'unknown', 'docker', 0.7),
    (r'container .* exited with code', 'unknown', 'docker', 0.8),
    (r'OCI runtime', 'unknown', 'docker', 0.8),

    # Kubernetes
    (r'kubectl|k8s|kubernetes', 'unknown', 'kubernetes', 0.6),
    (r'pod .* (failed|error|crash)', 'unknown', 'kubernetes', 0.7),
    (r'CrashLoopBackOff|ImagePullBackOff', 'unknown', 'kubernetes', 0.9),

    # AWS
    (r'AWS|aws-sdk|boto|botocore', 'unknown', 'aws', 0.6),
    (r'AccessDenied|InvalidAccessKeyId', 'unknown', 'aws', 0.7),
    (r'arn:aws:', 'unknown', 'aws', 0.8),

    # Generic cloud / HTTP
    (r'HTTP/\d\.\d\s+[45]\d{2}', 'unknown', 'http', 0.5),
    (r'ConnectionRefused|ConnectionTimeout', 'unknown', None, 0.3),
]


def detect_language(content: str, hint: Optional[str] = None) -> DetectionResult:
    """
    Detect the programming language and runtime from error content.

    Args:
        content: The error log content
        hint: Optional language hint from user (--lang flag)

    Returns:
        DetectionResult with language, optional runtime, and confidence
    """
    # If user provided explicit hint, trust it
    if hint and hint.lower() != 'auto':
        normalized = hint.lower()
        # Map common aliases
        aliases = {
            'js': 'javascript',
            'node': 'javascript',
            'nodejs': 'javascript',
            'ts': 'javascript',
            'typescript': 'javascript',
            'py': 'python',
            'python3': 'python',
            'golang': 'go',
            'jvm': 'java',
            'kotlin': 'java',
            'scala': 'java',
            'rb': 'ruby',
        }
        language = aliases.get(normalized, normalized)
        return DetectionResult(language=language, confidence=1.0)

    # Score each language based on pattern matches
    scores: dict[str, float] = {}
    runtimes: dict[str, str] = {}

    for pattern, language, runtime, weight in DETECTION_PATTERNS:
        matches = len(re.findall(pattern, content, re.MULTILINE | re.IGNORECASE))
        if matches > 0:
            # Diminishing returns for multiple matches
            score = weight * (1 + 0.1 * min(matches - 1, 5))
            scores[language] = scores.get(language, 0) + score
            if runtime:
                runtimes[language] = runtime

    if not scores:
        return DetectionResult(language='unknown', confidence=0.0)

    # Find best match
    best_lang = max(scores, key=scores.get)
    best_score = scores[best_lang]

    # Normalize confidence (cap at 1.0)
    confidence = min(best_score / 3.0, 1.0)

    return DetectionResult(
        language=best_lang,
        runtime=runtimes.get(best_lang),
        confidence=confidence
    )


def get_language_display_name(language: str) -> str:
    """Get a human-readable display name for a language."""
    names = {
        'python': 'Python',
        'javascript': 'JavaScript/Node.js',
        'java': 'Java/JVM',
        'go': 'Go',
        'rust': 'Rust',
        'c': 'C/C++',
        'ruby': 'Ruby',
        'php': 'PHP',
        'unknown': 'Unknown',
    }
    return names.get(language, language.title())
