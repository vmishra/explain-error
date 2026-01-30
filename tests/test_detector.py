"""Tests for language detection."""

import pytest

from explain_error.detector import detect_language, DetectionResult


class TestDetectLanguage:
    """Test language detection from error content."""

    def test_python_traceback(self):
        content = '''Traceback (most recent call last):
  File "app.py", line 10, in <module>
    main()
  File "app.py", line 5, in main
    raise ValueError("test")
ValueError: test'''
        result = detect_language(content)
        assert result.language == "python"
        assert result.confidence > 0.5

    def test_javascript_error(self):
        content = '''Error: Cannot find module 'express'
    at Function.Module._resolveFilename (node:internal/modules/cjs/loader:1077:15)
    at Function.Module._load (node:internal/modules/cjs/loader:922:27)
    at Object.<anonymous> (/app/server.js:1:17)'''
        result = detect_language(content)
        assert result.language == "javascript"
        assert result.runtime == "node"

    def test_java_exception(self):
        content = '''Exception in thread "main" java.lang.NullPointerException
	at com.example.Main.process(Main.java:25)
	at com.example.Main.main(Main.java:10)'''
        result = detect_language(content)
        assert result.language == "java"
        assert result.runtime == "jvm"

    def test_go_panic(self):
        content = '''panic: runtime error: invalid memory address or nil pointer dereference
[signal SIGSEGV: segmentation violation code=0x1 addr=0x0 pc=0x4a2c8f]

goroutine 1 [running]:
main.main()
	/app/main.go:15 +0x25'''
        result = detect_language(content)
        assert result.language == "go"

    def test_explicit_hint(self):
        content = "Some random error text"
        result = detect_language(content, hint="python")
        assert result.language == "python"
        assert result.confidence == 1.0

    def test_hint_aliases(self):
        """Test that language aliases are handled."""
        assert detect_language("error", hint="js").language == "javascript"
        assert detect_language("error", hint="node").language == "javascript"
        assert detect_language("error", hint="py").language == "python"
        assert detect_language("error", hint="golang").language == "go"

    def test_unknown_language(self):
        content = "Some generic error with no identifiable patterns"
        result = detect_language(content)
        assert result.language == "unknown"
        assert result.confidence == 0.0

    def test_kubernetes_detection(self):
        content = '''Error: CrashLoopBackOff
pod web-app-7d4f8b9c5-x2k9p failed to start'''
        result = detect_language(content)
        assert result.runtime == "kubernetes"
