# ActGPT Architecture

> AI-powered browser automation — from natural language to browser action.

---

## Overview

ActGPT translates natural language instructions into executable browser automation
code. It combines large language models (LLMs) with Selenium-based browser control,
a safety sandbox, and a plugin system to deliver a flexible, extensible automation
agent.

```
┌─────────────────────────────────────────────────────────────────┐
│                        User Interface                           │
│              CLI (click)  /  Python API  /  Docker              │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                      ActGPTAgent (core)                         │
│  ┌──────────┐  ┌──────────────┐  ┌───────────┐  ┌───────────┐ │
│  │ Settings  │  │ LLMBackbone  │  │ BrowserEnv│  │  Plugins  │ │
│  │ (config)  │  │  (llm.py)    │  │(browser.py│  │  System   │ │
│  └──────────┘  └──────────────┘  └───────────┘  └───────────┘ │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Safety Layer                               │
│        Code Validation  │  Sandbox Execution  │  Audit Log      │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Browser (Selenium WebDriver)                  │
│              Chrome  /  Firefox  /  Edge                        │
└─────────────────────────────────────────────────────────────────┘
```

---

## Module Descriptions

### `actgpt/core/` — Core Engine

The heart of ActGPT. Contains the agent orchestrator, browser environment, LLM
backbone, and configuration management.

| File | Purpose |
|------|---------|
| `config.py` | Pydantic-based configuration with multi-source loading (env vars, `.env`, YAML, CLI args). Defines `Settings`, `BrowserType`, `AIModel`, `SafetyLevel`. |
| `llm.py` | OpenAI Chat Completions wrapper with automatic retries (tenacity), token counting (tiktoken), and cost tracking. Supports GPT-4o, GPT-4o-mini, GPT-4-turbo, GPT-4, GPT-3.5-turbo. |
| `browser.py` | Multi-browser Selenium environment. Wraps navigation, element interaction, screenshot capture, and page observation in a high-level API used by generated code. |
| `agent.py` | The main `ActGPTAgent` — orchestrates the instruction → prompt → LLM → code → execution → result pipeline. Manages session state, action history, and interactive REPL. |

### `actgpt/plugins/` — Plugin System

Extensible plugin architecture for adding new capabilities without modifying core code.

- Plugins register via entry points or a discovery mechanism.
- Each plugin can provide new actions, prompt fragments, or post-processing hooks.
- Plugins receive the agent context (settings, browser, LLM) at initialization.

### `actgpt/safety/` — Safety & Sandboxing

Controls what generated code is allowed to do before it reaches the browser.

- **Code validation**: AST-based analysis blocks dangerous operations (file I/O,
  network calls outside the browser, `eval`/`exec` abuse, import of disallowed modules).
- **Sandbox execution**: Generated code runs in a restricted namespace with only
  the browser environment, approved builtins, and allowed imports.
- **Audit logging**: Every action, its generated code, and the execution result are
  logged for post-hoc review.

### `actgpt/utils/` — Utilities

Shared helpers used across the codebase.

- Logging setup (structlog-based structured logging).
- Token estimation helpers.
- File and path utilities.
- Retry / backoff helpers.

### `actgpt/cli/` — Command-Line Interface

Rich terminal UI built with `click` and `rich`.

| Command | Description |
|---------|-------------|
| `actgpt run` | Interactive REPL mode. Opens a browser and accepts instructions. |
| `actgpt execute "<instruction>"` | Execute a single instruction and exit. |
| `actgpt history` | Show recent action history. |
| `actgpt config --show / --validate / --init` | Manage configuration. |
| `actgpt version` | Print version and system info. |

---

## Data Flow

The complete lifecycle of a single user instruction:

```
 ┌──────────┐
 │  User    │  "Go to google.com and search for AI news"
 │  Input   │
 └────┬─────┘
      │
      ▼
 ┌──────────────┐
 │  Prompt      │  Combines: system prompt + page observation + user instruction
 │  Rendering   │  Uses Jinja2 templates for structured prompts
 └────┬─────────┘
      │
      ▼
 ┌──────────────┐
 │  LLM         │  Sends prompt to OpenAI Chat Completions API
 │  Generation  │  Returns Python code using the BrowserEnv API
 └────┬─────────┘
      │
      ▼
 ┌──────────────┐
 │  Code        │  AST parsing to detect dangerous patterns
 │  Validation  │  Checks against safety level rules
 └────┬─────────┘
      │ (passes validation)
      ▼
 ┌──────────────┐
 │  Sandbox     │  Executes code in restricted namespace
 │  Execution   │  Namespace includes: browser env, Keys, approved builtins
 └────┬─────────┘
      │
      ▼
 ┌──────────────┐
 │  Result      │  Captures return value, stdout, exceptions
 │  Collection  │  Takes optional screenshot for visual feedback
 └────┬─────────┘
      │
      ▼
 ┌──────────────┐
 │  History     │  Logs: instruction, generated code, result, timestamp, cost
 │  & Feedback  │  Displays result to user; feeds context for next instruction
 └──────────────┘
```

### Prompt Structure

Each LLM request includes:

1. **System prompt**: Defines the agent's role, available API (BrowserEnv methods),
   coding constraints, and safety rules.
2. **Page observation**: Current URL, page title, visible interactive elements
   (buttons, links, text fields) — gathered by `BrowserEnv.get_observation()`.
3. **Action history**: Recent actions and their results for context continuity.
4. **User instruction**: The natural language instruction to fulfill.

---

## Plugin System Design

Plugins extend ActGPT without forking the core codebase.

### Plugin Lifecycle

```
 1. Discovery   →  Scan entry points / plugin directory
 2. Loading     →  Import plugin module, validate interface
 3. Init        →  Plugin receives AgentContext (settings, browser, llm)
 4. Registration→  Plugin registers actions, hooks, prompt fragments
 5. Execution   →  Core invokes plugin hooks at defined extension points
 6. Teardown    →  Plugin cleanup on agent.close()
```

### Extension Points

| Hook | When | Use Case |
|------|------|----------|
| `on_before_prompt` | Before LLM call | Add domain-specific context to prompt |
| `on_after_generation` | After LLM returns code | Transform / augment generated code |
| `on_before_execution` | Before sandbox execution | Additional safety checks |
| `on_after_execution` | After execution completes | Log results, trigger side effects |
| `register_actions` | At initialization | Add new action types beyond code generation |

### Creating a Plugin

```python
# actgpt_my_plugin/plugin.py
from actgpt.plugins import BasePlugin, hook

class MyPlugin(BasePlugin):
    name = "my-plugin"

    @hook("on_before_prompt")
    def add_context(self, prompt_context: dict) -> dict:
        prompt_context["extra"] = "Custom context here"
        return prompt_context
```

---

## Safety Levels Explained

ActGPT provides three safety levels controlling what generated code is allowed to do.

### Strict

The most restrictive mode. Recommended for untrusted environments.

- **Allowed**: Navigation, element interaction, screenshots, page text extraction.
- **Blocked**: File system access, subprocess calls, network requests outside
  Selenium, dynamic imports, `exec()`/`eval()`, access to `os`, `sys`, `subprocess`.
- **Behavior**: Code is AST-analyzed; any disallowed node type causes rejection.

### Moderate (Default)

Balanced mode for typical use. Blocks known-dangerous patterns while allowing
reasonable flexibility.

- **Allowed**: Everything in strict, plus `time.sleep()`, `json`, `re`, `datetime`,
  basic string/math operations.
- **Blocked**: File writes, subprocess execution, network libraries (`requests`,
  `urllib`), dangerous builtins.
- **Behavior**: AST analysis with a broader allowlist. Warnings on suspicious patterns.

### Permissive

Minimal restrictions. Use only in fully trusted, isolated environments.

- **Allowed**: Most Python operations including file reads, additional imports.
- **Blocked**: Only the most dangerous operations (`subprocess`, `os.system`,
  `shutil.rmtree`).
- **Behavior**: Blocklist-based (blocks specific patterns rather than allowlisting).

---

## Configuration Hierarchy

Settings are resolved with the following priority (highest wins):

```
 1. CLI arguments         (--model, --browser, --headless, --safety)
 2. Constructor arguments  (Settings(model="gpt-4o"))
 3. Environment variables  (ACTGPT_MODEL=gpt-4o)
 4. .env file              (ACTGPT_MODEL=gpt-4o)
 5. YAML config file       (model: gpt-4o in conf/config.yaml)
 6. Built-in defaults      (defined in Settings field defaults)
```

### Config File Discovery

When no explicit config path is provided, ActGPT searches:

1. Path in `ACTGPT_CONFIG` environment variable
2. `./conf/config.yaml` (project-local)
3. Falls back to env vars / `.env` only

### Environment Variable Mapping

All settings can be set via environment variables with the `ACTGPT_` prefix:

| Setting | Environment Variable |
|---------|---------------------|
| `openai_api_key` | `ACTGPT_OPENAI_API_KEY` |
| `model` | `ACTGPT_MODEL` |
| `browser` | `ACTGPT_BROWSER` |
| `headless` | `ACTGPT_HEADLESS` |
| `safety_level` | `ACTGPT_SAFETY_LEVEL` |
| `cost_limit_usd` | `ACTGPT_COST_LIMIT_USD` |

---

## Docker Architecture

The Docker image provides a self-contained ActGPT environment with Chrome pre-installed.

```
┌─────────────────────────────────┐
│  python:3.12-slim base          │
│  + Google Chrome (headless)     │
│  + ActGPT (pip install -e .)    │
│                                 │
│  ENV ACTGPT_HEADLESS=true       │
│  ENV ACTGPT_BROWSER=chrome      │
│                                 │
│  ENTRYPOINT ["actgpt"]          │
│  CMD ["run"]                    │
└─────────────────────────────────┘
```

Usage:

```bash
docker build -t actgpt .
docker run -it -e ACTGPT_OPENAI_API_KEY=sk-... actgpt
docker run -e ACTGPT_OPENAI_API_KEY=sk-... actgpt execute "Go to example.com"
```

---

## CI/CD Pipeline

### Continuous Integration (`.github/workflows/ci.yml`)

```
 push/PR to main
      │
      ├── Lint (ruff check + ruff format)
      │
      ├── Test (Python 3.10, 3.11, 3.12)
      │   └── pytest + coverage → Codecov
      │
      └── Security (bandit + safety)
```

### Release (`.github/workflows/release.yml`)

```
 git tag v*
      │
      └── Build → Publish to PyPI (trusted publishing)
```

---

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Language | Python 3.10+ |
| AI Backend | OpenAI Chat Completions API |
| Browser Automation | Selenium WebDriver |
| Configuration | Pydantic + pydantic-settings |
| CLI | click + rich |
| Templating | Jinja2 |
| Token Counting | tiktoken |
| Retries | tenacity |
| Logging | structlog |
| Testing | pytest + pytest-cov |
| Linting | ruff |
| Type Checking | mypy |
| CI/CD | GitHub Actions |
| Packaging | PyPI (setuptools + build) |
| Containerization | Docker |
