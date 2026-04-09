"""ActGPT CLI — control your browser with natural language."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()


def _get_version() -> str:
    """Lazily retrieve the package version."""
    try:
        from actgpt import __version__

        return __version__
    except ImportError:
        return "2.0.0"


@click.group()
@click.version_option(version=_get_version(), prog_name="actgpt")
def cli() -> None:
    """ActGPT — AI-powered browser automation from the command line.

    Tell it what to do in plain English, and it controls the browser for you.
    """


@cli.command()
@click.option(
    "--config",
    "config_path",
    type=click.Path(exists=True),
    default=None,
    help="Path to YAML configuration file.",
)
@click.option(
    "--model",
    type=click.Choice(["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-4", "gpt-3.5-turbo"]),
    default=None,
    help="AI model to use (default: gpt-4o-mini).",
)
@click.option(
    "--browser",
    type=click.Choice(["chrome", "firefox", "edge"]),
    default=None,
    help="Browser backend (default: chrome).",
)
@click.option(
    "--headless",
    is_flag=True,
    default=False,
    help="Run browser in headless mode.",
)
@click.option(
    "--safety",
    type=click.Choice(["strict", "moderate", "permissive"]),
    default=None,
    help="Safety level for code execution (default: moderate).",
)
def run(
    config_path: Optional[str],
    model: Optional[str],
    browser: Optional[str],
    headless: bool,
    safety: Optional[str],
) -> None:
    """Start ActGPT in interactive mode.

    Opens a browser and enters a REPL where you can type natural language
    instructions. The agent translates them to browser actions and executes them.
    """
    from actgpt.core.config import Settings, load_settings, BrowserType, AIModel, SafetyLevel

    settings = _build_settings(config_path, model, browser, headless, safety)

    console.print(
        Panel(
            "[bold green]ActGPT Interactive Mode[/bold green]\n"
            f"Model: {settings.model.value} | Browser: {settings.browser.value} | "
            f"Headless: {settings.headless} | Safety: {settings.safety_level.value}",
            title="🤖 ActGPT",
            border_style="bright_blue",
        )
    )

    from actgpt.core.agent import ActGPTAgent

    agent = ActGPTAgent(settings)
    try:
        agent.interactive_loop()
    except KeyboardInterrupt:
        console.print("\n[yellow]Session interrupted by user.[/yellow]")
    finally:
        agent.close()
        console.print("[dim]Browser closed. Goodbye![/dim]")


@cli.command()
@click.argument("instruction")
@click.option(
    "--config",
    "config_path",
    type=click.Path(exists=True),
    default=None,
    help="Path to YAML configuration file.",
)
@click.option(
    "--model",
    type=click.Choice(["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-4", "gpt-3.5-turbo"]),
    default=None,
    help="AI model to use (default: gpt-4o-mini).",
)
@click.option(
    "--browser",
    type=click.Choice(["chrome", "firefox", "edge"]),
    default=None,
    help="Browser backend (default: chrome).",
)
@click.option(
    "--headless",
    is_flag=True,
    default=False,
    help="Run browser in headless mode.",
)
@click.option(
    "--safety",
    type=click.Choice(["strict", "moderate", "permissive"]),
    default=None,
    help="Safety level for code execution (default: moderate).",
)
def execute(
    instruction: str,
    config_path: Optional[str],
    model: Optional[str],
    browser: Optional[str],
    headless: bool,
    safety: Optional[str],
) -> None:
    """Execute a single natural language instruction.

    Example:

        actgpt execute "Go to google.com and search for AI news"
    """
    from actgpt.core.agent import ActGPTAgent

    settings = _build_settings(config_path, model, browser, headless, safety)

    console.print(f"[bold]Executing:[/bold] {instruction}")

    agent = ActGPTAgent(settings)
    try:
        result = agent.execute(instruction)
        console.print(Panel(str(result), title="✅ Result", border_style="green"))
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)
    finally:
        agent.close()


@cli.command()
@click.option(
    "--limit",
    type=int,
    default=20,
    help="Number of recent history entries to display (default: 20).",
)
def history(limit: int) -> None:
    """Show recent action history.

    Displays the most recent browser actions executed by ActGPT,
    loaded from the default history directory.
    """
    from actgpt.core.config import load_settings

    settings = load_settings()
    history_dir = Path(settings.history_dir)

    if not history_dir.exists():
        console.print("[yellow]No history directory found.[/yellow]")
        return

    history_files = sorted(history_dir.glob("*.json"), reverse=True)
    if not history_files:
        console.print("[yellow]No history entries found.[/yellow]")
        return

    table = Table(title=f"Recent Actions (last {limit})", show_lines=True)
    table.add_column("Timestamp", style="cyan", no_wrap=True)
    table.add_column("Instruction", style="white")
    table.add_column("Status", style="bold")

    entries_shown = 0
    for history_file in history_files:
        if entries_shown >= limit:
            break
        try:
            data = json.loads(history_file.read_text())
            entries = data if isinstance(data, list) else [data]
            for entry in entries:
                if entries_shown >= limit:
                    break
                timestamp = entry.get("timestamp", "unknown")
                instruction = entry.get("instruction", entry.get("action", "N/A"))
                status = entry.get("status", "unknown")
                style = "green" if status == "success" else "red"
                table.add_row(timestamp, str(instruction)[:80], f"[{style}]{status}[/{style}]")
                entries_shown += 1
        except (json.JSONDecodeError, KeyError):
            continue

    if entries_shown == 0:
        console.print("[yellow]No valid history entries found.[/yellow]")
    else:
        console.print(table)


@cli.command()
@click.option("--show", is_flag=True, help="Print the current resolved configuration.")
@click.option("--validate", "do_validate", is_flag=True, help="Validate configuration and report issues.")
@click.option("--init", "do_init", is_flag=True, help="Create a template configuration file.")
def config(show: bool, do_validate: bool, do_init: bool) -> None:
    """Show, validate, or initialize ActGPT configuration."""
    from actgpt.core.config import Settings, load_settings

    if do_init:
        _config_init()
        return

    if do_validate:
        _config_validate()
        return

    if show:
        _config_show()
        return

    # Default: show current config
    _config_show()


def _config_show() -> None:
    """Print the current resolved configuration."""
    from actgpt.core.config import load_settings

    try:
        settings = load_settings()
    except Exception as e:
        console.print(f"[bold red]Failed to load config:[/bold red] {e}")
        return

    table = Table(title="ActGPT Configuration", show_lines=True)
    table.add_column("Setting", style="cyan", no_wrap=True)
    table.add_column("Value", style="white")

    for field_name, field_info in type(settings).model_fields.items():
        value = getattr(settings, field_name)
        # Mask API key
        if "api_key" in field_name and value:
            display = value[:8] + "..." if len(str(value)) > 8 else "***"
        else:
            display = str(value)
        table.add_row(field_name, display)

    console.print(table)


def _config_validate() -> None:
    """Validate the current configuration and report issues."""
    from actgpt.core.config import load_settings

    issues: list[str] = []
    warnings: list[str] = []

    try:
        settings = load_settings()
    except Exception as e:
        console.print(f"[bold red]Configuration error:[/bold red] {e}")
        return

    # Check critical settings
    if not settings.openai_api_key:
        issues.append("OpenAI API key is not set. Set ACTGPT_OPENAI_API_KEY or add it to config.")
    elif not settings.openai_api_key.startswith("sk-"):
        warnings.append("API key does not start with 'sk-'. Is it a valid OpenAI key?")

    if settings.safety_level.value == "permissive":
        warnings.append("Safety level is 'permissive'. Use with caution.")

    if settings.cost_limit_usd > 50.0:
        warnings.append(f"Cost limit is ${settings.cost_limit_usd:.2f}. Consider lowering it.")

    if issues:
        console.print("[bold red]Issues found:[/bold red]")
        for issue in issues:
            console.print(f"  ❌ {issue}")
    else:
        console.print("[bold green]✅ No critical issues found.[/bold green]")

    if warnings:
        console.print("[bold yellow]Warnings:[/bold yellow]")
        for warning in warnings:
            console.print(f"  ⚠️  {warning}")


def _config_init() -> None:
    """Create a template configuration file."""
    template = """\
# ActGPT Configuration
# See https://github.com/sankeerthrao/ActGPT for full documentation.

# --- API Settings ---
openai_api_key: "sk-your-key-here"
# openai_base_url: null  # Custom OpenAI-compatible API endpoint
model: "gpt-4o-mini"
temperature: 0.0
max_tokens: 2048

# --- Browser Settings ---
browser: "chrome"
headless: false
user_data_dir: "user_data"
page_load_timeout: 30
implicit_wait: 3.0
window_width: 1920
window_height: 1080

# --- Safety ---
safety_level: "moderate"
max_actions_per_session: 100
blocked_domains: []
enable_screenshots: true

# --- Cost ---
cost_limit_usd: 10.0

# --- Logging ---
log_level: "INFO"
# log_file: null

# --- History ---
history_dir: ".actgpt_history"
max_history_entries: 1000
"""
    config_path = Path("conf/config.yaml")
    if config_path.exists():
        console.print(f"[yellow]Config file already exists:[/yellow] {config_path}")
        if not click.confirm("Overwrite?"):
            return

    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(template)
    console.print(f"[green]✅ Template config created:[/green] {config_path}")


@cli.command()
def version() -> None:
    """Print ActGPT version and system information."""
    import platform

    ver = _get_version()

    console.print(Panel(
        f"[bold]ActGPT[/bold] v{ver}\n"
        f"Python {platform.python_version()} on {platform.system()} {platform.machine()}",
        title="Version Info",
        border_style="bright_blue",
    ))


def _build_settings(
    config_path: Optional[str],
    model: Optional[str],
    browser: Optional[str],
    headless: bool,
    safety: Optional[str],
) -> "Settings":
    """Build Settings object by merging CLI arguments with config file / env vars."""
    from actgpt.core.config import Settings, load_settings, BrowserType, AIModel, SafetyLevel

    settings = load_settings(config_path)

    # Override with CLI args if provided
    overrides: dict = {}
    if model is not None:
        overrides["model"] = AIModel(model)
    if browser is not None:
        overrides["browser"] = BrowserType(browser)
    if headless:
        overrides["headless"] = True
    if safety is not None:
        overrides["safety_level"] = SafetyLevel(safety)

    if overrides:
        settings = settings.model_copy(update=overrides)

    return settings


if __name__ == "__main__":
    cli()
