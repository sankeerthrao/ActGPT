"""Output formatting helpers using *rich*.

Provides pretty-printed code blocks, status messages, tables, and cost
summaries for the CLI / interactive experience.
"""

from __future__ import annotations

from rich.console import Console
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

console = Console()


def print_code(code: str, language: str = "python") -> None:
    """Print *code* with syntax highlighting."""
    syntax = Syntax(code, language, theme="monokai", line_numbers=True)
    console.print(syntax)


def print_action(action: str, detail: str = "") -> None:
    """Print a formatted action indicator (bold cyan label)."""
    label = Text(f"▶ {action}", style="bold cyan")
    if detail:
        label.append(f"  {detail}", style="dim")
    console.print(label)


def print_error(message: str) -> None:
    """Print a red error message."""
    console.print(Text(f"✗ {message}", style="bold red"))


def print_success(message: str) -> None:
    """Print a green success message."""
    console.print(Text(f"✓ {message}", style="bold green"))


def print_observation(elements: list[dict]) -> None:
    """Print a table of observed page elements.

    Each dict in *elements* is expected to have keys like ``tag``, ``text``,
    ``id``, ``class``, ``href``, etc.  Missing keys are rendered as ``—``.
    """
    if not elements:
        console.print(Text("  (no elements observed)", style="dim"))
        return

    table = Table(title="Page Elements", show_lines=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("Tag", style="cyan")
    table.add_column("Text", max_width=50)
    table.add_column("ID", style="green")
    table.add_column("Class", style="yellow", max_width=30)
    table.add_column("Href", style="blue", max_width=40)

    for idx, el in enumerate(elements, 1):
        table.add_row(
            str(idx),
            el.get("tag", "—"),
            _truncate(el.get("text", "—"), 50),
            el.get("id", "—"),
            _truncate(el.get("class", "—"), 30),
            _truncate(el.get("href", "—"), 40),
        )

    console.print(table)


def format_cost(stats: dict) -> str:
    """Return a nicely formatted multi-line cost / usage summary.

    Expected *stats* keys (all optional):
        ``prompt_tokens``, ``completion_tokens``, ``total_tokens``,
        ``total_cost_usd``, ``model``, ``actions``.
    """
    lines: list[str] = ["─── Usage Summary ───"]

    if "model" in stats:
        lines.append(f"  Model        : {stats['model']}")
    if "actions" in stats:
        lines.append(f"  Actions      : {stats['actions']}")
    if "prompt_tokens" in stats:
        lines.append(f"  Prompt tokens: {stats['prompt_tokens']:,}")
    if "completion_tokens" in stats:
        lines.append(f"  Compl. tokens: {stats['completion_tokens']:,}")
    if "total_tokens" in stats:
        lines.append(f"  Total tokens : {stats['total_tokens']:,}")
    if "total_cost_usd" in stats:
        lines.append(f"  Total cost   : ${stats['total_cost_usd']:.4f}")

    lines.append("─────────────────────")
    return "\n".join(lines)


def _truncate(text: str, length: int) -> str:
    """Truncate *text* to *length* characters, adding an ellipsis if needed."""
    if len(text) <= length:
        return text
    return text[: length - 1] + "…"
