"""Tests for error parsing."""

import pytest

from explain_error.parser import parse_error, extract_key_information


class TestParseError:
    """Test error parsing functionality."""

    def test_python_error_extraction(self):
        content = '''Traceback (most recent call last):
  File "app.py", line 10, in <module>
    main()
ValueError: invalid value'''
        parsed = parse_error(content, "python")
        assert parsed.error_type == "ValueError"
        assert parsed.error_message == "invalid value"
        assert len(parsed.stack_frames) > 0

    def test_javascript_error_extraction(self):
        content = '''TypeError: Cannot read property 'foo' of undefined
    at Object.<anonymous> (/app/index.js:10:5)
    at Module._compile (internal/modules/cjs/loader.js:1063:30)'''
        parsed = parse_error(content, "javascript")
        assert parsed.error_type == "TypeError"
        assert "undefined" in parsed.error_message

    def test_java_exception_chain(self):
        content = '''Exception in thread "main" java.lang.RuntimeException: Failed
	at Main.main(Main.java:10)
Caused by: java.io.IOException: File not found
	at FileReader.read(FileReader.java:50)'''
        parsed = parse_error(content, "java")
        assert "RuntimeException" in parsed.error_type or "IOException" in str(parsed.stack_frames)

    def test_go_panic_extraction(self):
        content = '''panic: runtime error: index out of range [5] with length 3

goroutine 1 [running]:
main.main()
	/app/main.go:10 +0x45'''
        parsed = parse_error(content, "go")
        assert "index out of range" in parsed.error_message

    def test_extract_key_information_truncation(self):
        """Test that long stack traces are truncated properly."""
        frames = [f"  at frame{i}(file.js:{i})" for i in range(50)]
        content = "Error: test\n" + "\n".join(frames)
        parsed = parse_error(content, "javascript")

        key_info = extract_key_information(parsed, max_frames=10)
        assert "frames omitted" in key_info

    def test_empty_content(self):
        parsed = parse_error("", "unknown")
        assert parsed.error_type is None
        assert parsed.error_message is None
        assert len(parsed.stack_frames) == 0

    def test_raw_content_preserved(self):
        content = "Some error content"
        parsed = parse_error(content, "unknown")
        assert parsed.raw_content == content
