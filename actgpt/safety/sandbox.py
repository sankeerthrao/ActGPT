"""Sandboxed execution environment for AI-generated code.

Replaces the dangerous raw ``exec()`` pattern in the original demo with
AST-level analysis and restricted namespace execution.
"""

from __future__ import annotations

import ast
import contextlib
import io
import logging
from typing import Optional

from actgpt.core.config import SafetyLevel

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Blocked patterns — names and attributes that should never appear in
# AI-generated action code.
# ---------------------------------------------------------------------------

# Fully-qualified attribute chains that are always blocked (MODERATE+).
_BLOCKED_ATTRIBUTES: set[str] = {
    "os.system",
    "os.popen",
    "os.exec",
    "os.execl",
    "os.execle",
    "os.execlp",
    "os.execv",
    "os.execve",
    "os.execvp",
    "os.execvpe",
    "os.spawn",
    "os.spawnl",
    "os.spawnle",
    "subprocess.run",
    "subprocess.call",
    "subprocess.check_call",
    "subprocess.check_output",
    "subprocess.Popen",
    "sys.exit",
    "pathlib.Path.write_text",
    "pathlib.Path.write_bytes",
}

# Module-level names that are always blocked (MODERATE+).
_BLOCKED_MODULES: set[str] = {
    "subprocess",
    "requests",
    "urllib",
    "socket",
    "http",
    "ftplib",
    "smtplib",
    "telnetlib",
    "xmlrpc",
}

# Built-in function names that are blocked (MODERATE+).
_BLOCKED_BUILTINS: set[str] = {
    "eval",
    "exec",
    "compile",
    "__import__",
    "open",
    "quit",
    "exit",
    "breakpoint",
}

# Dunder attributes that should never be accessed.
_BLOCKED_DUNDERS: set[str] = {
    "__builtins__",
    "__subclasses__",
    "__globals__",
    "__code__",
    "__import__",
}

# Names allowed in STRICT mode (whitelisted builtins + env).
_STRICT_ALLOWED_NAMES: set[str] = {
    "env",
    "Keys",
    "time",
    "print",
    "len",
    "str",
    "int",
    "float",
    "bool",
    "range",
    "enumerate",
    "list",
    "dict",
    "tuple",
    "set",
    "True",
    "False",
    "None",
    "zip",
    "sorted",
    "reversed",
    "min",
    "max",
    "abs",
    "isinstance",
    "type",
}

_STRICT_ALLOWED_ATTRS: set[str] = {
    "time.sleep",
}


# ---------------------------------------------------------------------------
# AST visitor that collects violations
# ---------------------------------------------------------------------------


class _SafetyVisitor(ast.NodeVisitor):
    """Walk an AST and collect safety violations based on the safety level."""

    def __init__(self, safety_level: SafetyLevel) -> None:
        self.safety_level = safety_level
        self.violations: list[str] = []

    # -- helpers --------------------------------------------------------

    def _attr_chain(self, node: ast.Attribute) -> str | None:
        """Return dotted attribute chain like ``os.system``."""
        parts: list[str] = [node.attr]
        current = node.value
        while isinstance(current, ast.Attribute):
            parts.append(current.attr)
            current = current.value
        if isinstance(current, ast.Name):
            parts.append(current.id)
        else:
            return None
        return ".".join(reversed(parts))

    # -- visitors -------------------------------------------------------

    def visit_Import(self, node: ast.Import) -> None:  # noqa: N802
        for alias in node.names:
            module_root = alias.name.split(".")[0]
            if self.safety_level == SafetyLevel.STRICT:
                if module_root not in ("time",):
                    self.violations.append(
                        f"Import '{alias.name}' is not allowed in STRICT mode."
                    )
            elif self.safety_level == SafetyLevel.MODERATE:
                if module_root in _BLOCKED_MODULES:
                    self.violations.append(
                        f"Import of blocked module '{alias.name}'."
                    )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:  # noqa: N802
        module = node.module or ""
        module_root = module.split(".")[0]
        if self.safety_level == SafetyLevel.STRICT:
            if module_root not in ("time",):
                self.violations.append(
                    f"Import from '{module}' is not allowed in STRICT mode."
                )
        elif self.safety_level == SafetyLevel.MODERATE:
            if module_root in _BLOCKED_MODULES:
                self.violations.append(
                    f"Import from blocked module '{module}'."
                )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:  # noqa: N802
        func = node.func

        # Direct name calls: eval(), exec(), open(), __import__(), etc.
        if isinstance(func, ast.Name):
            if self.safety_level == SafetyLevel.STRICT:
                if func.id not in _STRICT_ALLOWED_NAMES:
                    self.violations.append(
                        f"Call to '{func.id}()' is not allowed in STRICT mode."
                    )
            elif self.safety_level == SafetyLevel.MODERATE:
                if func.id in _BLOCKED_BUILTINS:
                    self.violations.append(
                        f"Call to blocked builtin '{func.id}()'."
                    )

        # Attribute calls: os.system(), subprocess.run(), etc.
        if isinstance(func, ast.Attribute):
            chain = self._attr_chain(func)
            if chain is not None:
                if self.safety_level == SafetyLevel.STRICT:
                    if chain not in _STRICT_ALLOWED_ATTRS:
                        # Allow env.* and Keys.* calls
                        root = chain.split(".")[0]
                        if root not in ("env", "Keys"):
                            self.violations.append(
                                f"Call to '{chain}()' is not allowed in STRICT mode."
                            )
                elif self.safety_level == SafetyLevel.MODERATE:
                    if chain in _BLOCKED_ATTRIBUTES:
                        self.violations.append(
                            f"Call to blocked function '{chain}()'."
                        )

        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:  # noqa: N802
        # Block dunder access regardless of call context.
        if node.attr in _BLOCKED_DUNDERS:
            if self.safety_level in (SafetyLevel.STRICT, SafetyLevel.MODERATE):
                self.violations.append(
                    f"Access to dangerous attribute '{node.attr}' is blocked."
                )
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:  # noqa: N802
        if self.safety_level in (SafetyLevel.STRICT, SafetyLevel.MODERATE):
            if node.id in _BLOCKED_DUNDERS:
                self.violations.append(
                    f"Reference to dangerous name '{node.id}' is blocked."
                )
        self.generic_visit(node)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def validate_code(
    code: str, safety_level: SafetyLevel
) -> tuple[bool, list[str]]:
    """Validate code without executing it.

    Returns:
        A tuple of ``(is_safe, violations)`` where *violations* is a list of
        human-readable strings describing each problem found.
    """
    if safety_level == SafetyLevel.PERMISSIVE:
        # In permissive mode we only check for syntax errors.
        try:
            ast.parse(code)
        except SyntaxError as exc:
            return False, [f"Syntax error: {exc}"]
        return True, []

    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return False, [f"Syntax error: {exc}"]

    visitor = _SafetyVisitor(safety_level)
    visitor.visit(tree)

    is_safe = len(visitor.violations) == 0
    return is_safe, visitor.violations


class CodeSandbox:
    """Execute AI-generated code in a restricted environment.

    Parameters:
        safety_level: The :class:`SafetyLevel` governing which operations
            are allowed.  Defaults to ``MODERATE``.
    """

    def __init__(self, safety_level: SafetyLevel = SafetyLevel.MODERATE) -> None:
        self.safety_level = safety_level

    def execute(
        self,
        code: str,
        allowed_globals: dict | None = None,
    ) -> dict:
        """Execute *code* inside the sandbox.

        Parameters:
            code: Python source code to execute.
            allowed_globals: Additional names to inject into the execution
                namespace.  The caller typically passes ``env``, ``Keys``,
                ``time``, etc.

        Returns:
            A dict with keys ``success``, ``output``, ``error``, and
            ``locals``.
        """
        logger.info("Sandbox executing code (safety_level=%s)", self.safety_level.value)
        logger.debug("Code to execute:\n%s", code)

        # 1. Parse -----------------------------------------------------------
        try:
            tree = ast.parse(code)
        except SyntaxError as exc:
            msg = f"Syntax error in generated code: {exc}"
            logger.warning(msg)
            return {
                "success": False,
                "output": "",
                "error": msg,
                "locals": {},
            }

        # 2. AST safety check ------------------------------------------------
        if self.safety_level != SafetyLevel.PERMISSIVE:
            visitor = _SafetyVisitor(self.safety_level)
            visitor.visit(tree)
            if visitor.violations:
                violations_str = "; ".join(visitor.violations)
                msg = f"Code blocked by safety check: {violations_str}"
                logger.warning(msg)
                return {
                    "success": False,
                    "output": "",
                    "error": msg,
                    "locals": {},
                }

        # 3. Build restricted namespace --------------------------------------
        namespace: dict = {}
        if allowed_globals is not None:
            namespace.update(allowed_globals)

        # Provide a minimal set of safe builtins.
        safe_builtins = {
            "print": print,
            "len": len,
            "str": str,
            "int": int,
            "float": float,
            "bool": bool,
            "range": range,
            "enumerate": enumerate,
            "list": list,
            "dict": dict,
            "tuple": tuple,
            "set": set,
            "zip": zip,
            "sorted": sorted,
            "reversed": reversed,
            "min": min,
            "max": max,
            "abs": abs,
            "isinstance": isinstance,
            "type": type,
            "True": True,
            "False": False,
            "None": None,
            "hasattr": hasattr,
            "getattr": getattr,
        }

        if self.safety_level == SafetyLevel.PERMISSIVE:
            # In permissive mode expose standard builtins.
            namespace.setdefault("__builtins__", __builtins__)
        else:
            namespace["__builtins__"] = safe_builtins

        # 4. Execute with captured stdout ------------------------------------
        stdout_buf = io.StringIO()
        local_ns: dict = {}

        try:
            with contextlib.redirect_stdout(stdout_buf):
                exec(compile(tree, filename="<actgpt-sandbox>", mode="exec"), namespace, local_ns)  # noqa: S102
        except Exception as exc:
            msg = f"{type(exc).__name__}: {exc}"
            logger.error("Sandbox execution error: %s", msg)
            return {
                "success": False,
                "output": stdout_buf.getvalue(),
                "error": msg,
                "locals": _filter_locals(local_ns),
            }

        logger.info("Sandbox execution succeeded.")
        return {
            "success": True,
            "output": stdout_buf.getvalue(),
            "error": None,
            "locals": _filter_locals(local_ns),
        }


def _filter_locals(ns: dict) -> dict:
    """Return only non-internal local variables from a namespace."""
    return {
        k: v
        for k, v in ns.items()
        if not k.startswith("_") and not callable(v)
    }
