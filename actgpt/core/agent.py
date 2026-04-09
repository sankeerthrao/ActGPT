"""ActGPTAgent — the main orchestrator for AI-driven browser automation.

Ties together the browser environment, LLM backbone, code sandbox, plugin
registry, action history, and prompt engine into a single cohesive agent
that can execute natural-language instructions against a live browser.
"""

from __future__ import annotations

import logging
import time as _time
from datetime import datetime, timezone
from typing import Any, Optional

from rich.console import Console
from rich.prompt import Prompt

from actgpt.core.browser import BrowserEnv
from actgpt.core.config import Settings
from actgpt.core.history import ActionHistory, ActionRecord
from actgpt.core.llm import LLMBackbone
from actgpt.core.prompts import SYSTEM_PROMPT, render_code_prompt, render_qa_prompt
from actgpt.plugins import FormsPlugin, NavigationPlugin, PluginRegistry, SearchPlugin
from actgpt.safety.sandbox import CodeSandbox
from actgpt.utils.formatting import print_action, print_code, print_error, print_success
from actgpt.utils.logging import setup_logging

logger = logging.getLogger(__name__)


class ActGPTAgent:
    """High-level browser automation agent powered by an LLM.

    Orchestrates prompt rendering, code generation, safety validation,
    sandboxed execution, and action history recording.

    Usage::

        from actgpt import ActGPTAgent, Settings

        settings = Settings(openai_api_key="sk-...")
        with ActGPTAgent(settings) as agent:
            result = agent.execute("Go to google.com and search for 'AI news'")
            print(result)
    """

    def __init__(
        self,
        settings: Settings,
        browser: Optional[BrowserEnv] = None,
    ) -> None:
        # Setup logging first so all subsequent components use it
        setup_logging(level=settings.log_level, log_file=settings.log_file)

        self.settings = settings
        self.browser = browser or BrowserEnv(settings)
        self.llm = LLMBackbone(settings)
        self.sandbox = CodeSandbox(settings.safety_level)
        self.history = ActionHistory(
            history_dir=settings.history_dir,
            max_entries=settings.max_history_entries,
        )

        # Plugin registry — register default plugins (skip if already registered)
        self.plugins = PluginRegistry()
        for plugin_cls in (NavigationPlugin, FormsPlugin, SearchPlugin):
            plugin = plugin_cls()
            if plugin.name not in self.plugins.list_plugins():
                self.plugins.register(plugin)

        self._console = Console()
        logger.info("ActGPTAgent initialized (model=%s, safety=%s)", settings.model.value, settings.safety_level.value)

    # ------------------------------------------------------------------
    # Main execution
    # ------------------------------------------------------------------

    def execute(self, instruction: str) -> dict[str, Any]:
        """Execute a natural-language instruction against the browser.

        This is the main entry point. It renders a prompt, calls the LLM to
        generate Python code, validates the code for safety, executes it in
        a sandboxed environment, and records the result in history.

        Args:
            instruction: Natural-language description of the task.

        Returns:
            Dict with keys: ``success``, ``generated_code``, ``output``,
            ``error``, ``cost``.
        """
        start_time = _time.monotonic()
        generated_code = ""
        output = ""
        error: Optional[str] = None
        success = False
        cost = 0.0

        try:
            # 1. Build plugin context
            plugin_context = self.plugins.get_prompt_context() if self.plugins else ""

            # 2. Render the code generation prompt
            prompt = render_code_prompt(instruction, plugin_context=plugin_context)

            # 3. Call LLM to generate code
            generated_code = self.llm.generate_code(prompt, system_prompt=SYSTEM_PROMPT)

            # 4. Execute code in sandbox (sandbox validates safety internally)
            from selenium.webdriver.common.keys import Keys

            exec_globals: dict[str, Any] = {
                "env": self.browser,
                "Keys": Keys,
                "time": _time,
                "print": print,
            }
            result = self.sandbox.execute(generated_code, exec_globals)
            success = result["success"]
            output = result.get("output", "")
            if not success:
                error = result.get("error", "Sandbox execution failed")

            # Estimate cost from last LLM request
            if self.llm.usage.request_history:
                cost = self.llm.usage.request_history[-1].get("cost_usd", 0.0)

        except Exception as exc:
            error = str(exc)
            logger.error("Execution failed: %s", error)

        # 6. Record in history
        duration = _time.monotonic() - start_time
        current_url = ""
        try:
            current_url = self.browser.get_current_url()
        except Exception:
            pass

        record = ActionRecord(
            timestamp=datetime.now(timezone.utc).isoformat(),
            instruction=instruction,
            generated_code=generated_code,
            success=success,
            error=error,
            url=current_url,
            duration_seconds=round(duration, 3),
            cost_usd=round(cost, 6),
        )
        self.history.record(record)

        return {
            "success": success,
            "generated_code": generated_code,
            "output": output,
            "error": error,
            "cost": cost,
        }

    # ------------------------------------------------------------------
    # Q&A
    # ------------------------------------------------------------------

    def ask(self, question: str) -> str:
        """Ask the AI a question about the current page content.

        Extracts visible text from the page, renders a Q&A prompt, and
        calls the LLM to produce an answer.

        Args:
            question: The question to ask.

        Returns:
            The AI's answer as a string.
        """
        context = self.browser.get_page_text()
        prompt = render_qa_prompt(question, context=context)
        return self.llm.generate(prompt, system_prompt=SYSTEM_PROMPT)

    # ------------------------------------------------------------------
    # Convenience methods
    # ------------------------------------------------------------------

    def navigate(self, url: str) -> None:
        """Navigate the browser to a URL.

        Args:
            url: The URL to navigate to.
        """
        self.browser.get(url)

    def screenshot(self, filepath: str) -> bytes:
        """Capture a screenshot of the current page.

        Args:
            filepath: Path to save the screenshot PNG.

        Returns:
            Raw PNG bytes.
        """
        return self.browser.take_screenshot(filepath=filepath)

    def get_history(self) -> ActionHistory:
        """Return the action history instance."""
        return self.history

    def get_usage(self) -> str:
        """Return a human-readable LLM usage summary."""
        return self.llm.usage.summary()

    # ------------------------------------------------------------------
    # Interactive REPL
    # ------------------------------------------------------------------

    def interactive_loop(self) -> None:
        """Run an interactive REPL for issuing instructions.

        Loops until the user types ``quit`` or ``exit``. Uses Rich console
        for coloured input and output, replacing the original demo.py main
        function.
        """
        self._console.print(
            "\n[bold green]ActGPT Interactive Mode[/bold green]",
            highlight=False,
        )
        self._console.print(
            "Type an instruction and press Enter. Type [bold]quit[/bold] or "
            "[bold]exit[/bold] to stop.\n",
            highlight=False,
        )

        while True:
            try:
                instruction = Prompt.ask("[bold cyan]instruction[/bold cyan]")
            except (EOFError, KeyboardInterrupt):
                self._console.print("\n[yellow]Exiting...[/yellow]")
                break

            instruction = instruction.strip()
            if not instruction:
                continue
            if instruction.lower() in ("quit", "exit"):
                self._console.print("[yellow]Goodbye![/yellow]")
                break

            # Handle "ask:" prefix for Q&A mode
            if instruction.lower().startswith("ask:"):
                question = instruction[4:].strip()
                if question:
                    answer = self.ask(question)
                    self._console.print(f"\n[bold magenta]Answer:[/bold magenta] {answer}\n")
                continue

            print_action(instruction)

            result = self.execute(instruction)

            if result["generated_code"]:
                print_code(result["generated_code"])

            if result["success"]:
                print_success("Action completed successfully.")
                if result["output"]:
                    self._console.print(f"[dim]{result['output']}[/dim]")
            else:
                print_error(result["error"] or "Unknown error")

            self._console.print(f"[dim]Cost: ${result['cost']:.6f}[/dim]\n")

        # Save history on exit
        self.history.save()
        self._console.print(f"[dim]{self.history.summary()}[/dim]")
        self._console.print(f"[dim]{self.get_usage()}[/dim]")

    # ------------------------------------------------------------------
    # Lifecycle / context manager
    # ------------------------------------------------------------------

    def close(self) -> None:
        """Clean up resources — close the browser and save history."""
        try:
            self.history.save()
        except Exception as exc:
            logger.warning("Failed to save history on close: %s", exc)

        try:
            self.browser.close()
        except Exception as exc:
            logger.warning("Failed to close browser: %s", exc)

        logger.info("ActGPTAgent closed.")

    def __enter__(self) -> ActGPTAgent:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()
