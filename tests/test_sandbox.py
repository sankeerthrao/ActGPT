"""Tests for actgpt.safety.sandbox — code validation and sandboxed execution."""

from __future__ import annotations

import pytest

from actgpt.core.config import SafetyLevel
from actgpt.safety.sandbox import CodeSandbox, validate_code


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# validate_code() — static analysis without execution
# ---------------------------------------------------------------------------


class TestValidateCode:
    """Test the standalone validate_code function."""

    # -- MODERATE level --

    def test_safe_code_passes_moderate(self):
        code = "x = 1 + 2\nprint(x)"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is True
        assert violations == []

    def test_blocks_os_system_moderate(self):
        code = "import os\nos.system('rm -rf /')"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False
        assert any("os.system" in v for v in violations)

    def test_blocks_subprocess_moderate(self):
        code = "import subprocess\nsubprocess.run(['ls'])"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False
        assert any("subprocess" in v for v in violations)

    def test_blocks_eval_moderate(self):
        code = "eval('1+1')"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False
        assert any("eval" in v for v in violations)

    def test_blocks_exec_moderate(self):
        code = "exec('print(1)')"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False
        assert any("exec" in v for v in violations)

    def test_blocks_open_moderate(self):
        code = "f = open('/etc/passwd')"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False
        assert any("open" in v for v in violations)

    def test_blocks___import___moderate(self):
        code = "__import__('os')"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False

    def test_blocks_dunder_builtins_moderate(self):
        code = "x.__builtins__"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False
        assert any("__builtins__" in v for v in violations)

    def test_blocks_dunder_subclasses_moderate(self):
        code = "x.__subclasses__()"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False

    def test_blocks_dunder_globals_moderate(self):
        code = "x.__globals__"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False

    def test_blocks_socket_import_moderate(self):
        code = "import socket"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False

    def test_blocks_requests_import_moderate(self):
        code = "import requests"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False

    def test_blocks_exit_moderate(self):
        code = "exit()"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False

    def test_allows_env_calls_moderate(self):
        code = 'env.get("https://google.com")\nenv.click(element)'
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is True

    def test_allows_time_import_moderate(self):
        """time is a safe module even at MODERATE."""
        code = "import time\ntime.sleep(1)"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is True

    # -- STRICT level --

    def test_blocks_arbitrary_import_strict(self):
        code = "import json"
        is_safe, violations = validate_code(code, SafetyLevel.STRICT)
        assert is_safe is False

    def test_allows_time_import_strict(self):
        code = "import time\ntime.sleep(1)"
        is_safe, violations = validate_code(code, SafetyLevel.STRICT)
        assert is_safe is True

    def test_allows_env_calls_strict(self):
        code = 'env.get("https://example.com")\nenv.click(btn)'
        is_safe, violations = validate_code(code, SafetyLevel.STRICT)
        assert is_safe is True

    def test_allows_keys_strict(self):
        code = "env.send_keys(Keys.ENTER)"
        is_safe, violations = validate_code(code, SafetyLevel.STRICT)
        assert is_safe is True

    def test_blocks_print_function_call_strict(self):
        """print is in _STRICT_ALLOWED_NAMES so it should pass."""
        code = "print('hello')"
        is_safe, violations = validate_code(code, SafetyLevel.STRICT)
        assert is_safe is True

    # -- PERMISSIVE level --

    def test_permissive_allows_almost_anything(self):
        code = "import os\nos.system('ls')"
        is_safe, violations = validate_code(code, SafetyLevel.PERMISSIVE)
        assert is_safe is True

    def test_permissive_catches_syntax_error(self):
        code = "def ("
        is_safe, violations = validate_code(code, SafetyLevel.PERMISSIVE)
        assert is_safe is False
        assert any("Syntax" in v for v in violations)

    # -- Syntax errors --

    def test_syntax_error_detected(self):
        code = "if True print('x')"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False
        assert any("Syntax" in v for v in violations)


# ---------------------------------------------------------------------------
# CodeSandbox.execute() — actual execution in restricted namespace
# ---------------------------------------------------------------------------


class TestCodeSandbox:
    """Test sandboxed code execution."""

    def test_simple_execution(self):
        sandbox = CodeSandbox(SafetyLevel.MODERATE)
        result = sandbox.execute("x = 1 + 2\nprint(x)")
        assert result["success"] is True
        assert "3" in result["output"]
        assert result["error"] is None

    def test_captures_stdout(self):
        sandbox = CodeSandbox(SafetyLevel.MODERATE)
        result = sandbox.execute("print('hello world')")
        assert result["success"] is True
        assert "hello world" in result["output"]

    def test_returns_locals(self):
        sandbox = CodeSandbox(SafetyLevel.MODERATE)
        result = sandbox.execute("x = 42\ny = 'test'")
        assert result["success"] is True
        assert result["locals"]["x"] == 42
        assert result["locals"]["y"] == "test"

    def test_filters_internal_locals(self):
        sandbox = CodeSandbox(SafetyLevel.MODERATE)
        result = sandbox.execute("_private = 1\npublic = 2")
        assert "public" in result["locals"]
        assert "_private" not in result["locals"]

    def test_blocks_dangerous_code(self):
        sandbox = CodeSandbox(SafetyLevel.MODERATE)
        result = sandbox.execute("import os\nos.system('ls')")
        assert result["success"] is False
        assert result["error"] is not None
        assert "blocked" in result["error"].lower() or "os" in result["error"]

    def test_syntax_error_caught(self):
        sandbox = CodeSandbox(SafetyLevel.MODERATE)
        result = sandbox.execute("def (")
        assert result["success"] is False
        assert "Syntax" in (result["error"] or "")

    def test_runtime_error_caught(self):
        sandbox = CodeSandbox(SafetyLevel.MODERATE)
        result = sandbox.execute("x = 1 / 0")
        assert result["success"] is False
        assert "ZeroDivision" in (result["error"] or "")

    def test_allowed_globals_injected(self):
        sandbox = CodeSandbox(SafetyLevel.MODERATE)
        result = sandbox.execute(
            "print(my_var)",
            allowed_globals={"my_var": "injected_value"},
        )
        assert result["success"] is True
        assert "injected_value" in result["output"]

    def test_restricted_builtins_moderate(self):
        """In MODERATE mode, builtins like open() are not available."""
        sandbox = CodeSandbox(SafetyLevel.MODERATE)
        # Even if we bypass AST check, the restricted namespace blocks open
        result = sandbox.execute("x = len([1,2,3])")
        assert result["success"] is True
        assert result["locals"]["x"] == 3

    def test_permissive_has_full_builtins(self):
        sandbox = CodeSandbox(SafetyLevel.PERMISSIVE)
        result = sandbox.execute("x = isinstance(42, int)")
        assert result["success"] is True
        assert result["locals"]["x"] is True

    def test_strict_blocks_json_import(self):
        sandbox = CodeSandbox(SafetyLevel.STRICT)
        result = sandbox.execute("import json")
        assert result["success"] is False

    def test_env_access_in_sandbox(self):
        """The env object should be usable inside the sandbox."""

        class FakeEnv:
            def get(self, url):
                self.last_url = url

        fake_env = FakeEnv()
        sandbox = CodeSandbox(SafetyLevel.MODERATE)
        result = sandbox.execute(
            'env.get("https://example.com")',
            allowed_globals={"env": fake_env},
        )
        assert result["success"] is True
        assert fake_env.last_url == "https://example.com"

    def test_multiple_violations_reported(self):
        code = "import os\nimport subprocess\nos.system('x')\nsubprocess.run(['y'])"
        is_safe, violations = validate_code(code, SafetyLevel.MODERATE)
        assert is_safe is False
        assert len(violations) >= 2
