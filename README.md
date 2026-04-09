# 🤖 ActGPT

**AI-powered browser automation — tell it what to do, and it does it.**

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![CI](https://github.com/sankeerthrao/ActGPT/actions/workflows/ci.yml/badge.svg)](https://github.com/sankeerthrao/ActGPT/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/actgpt.svg)](https://pypi.org/project/actgpt/)

ActGPT is an AI agent that translates natural language instructions into real browser actions. Search Google, fill out forms, navigate websites, post on social media — all by describing what you want in plain English.

---

## ✨ Features

- **Natural Language Control** — Describe what you want done; ActGPT writes and executes the browser automation code.
- **Multi-Browser Support** — Chrome, Firefox, and Edge via Selenium WebDriver.
- **GPT-4o Powered** — Uses OpenAI's latest models with automatic retries and cost tracking.
- **Safety Sandbox** — AST-based code validation prevents dangerous operations before execution.
- **Rich CLI** — Beautiful terminal interface with interactive and single-command modes.
- **Plugin System** — Extend capabilities without modifying the core codebase.
- **Configuration Flexibility** — YAML files, environment variables, `.env`, or CLI flags — your choice.
- **Cost Tracking** — Real-time token usage and cost estimation with configurable limits.
- **Docker Ready** — Run headless in containers with Chrome pre-installed.
- **Action History** — Review and replay past automation sessions.

---

## 🚀 Quick Start

### Installation

```bash
pip install actgpt
```

Or install from source:

```bash
git clone https://github.com/sankeerthrao/ActGPT.git
cd ActGPT
pip install -e ".[dev]"
```

### Configuration

Set your OpenAI API key:

```bash
export ACTGPT_OPENAI_API_KEY="sk-your-key-here"
```

Or create a config file:

```bash
actgpt config --init
# Edit conf/config.yaml with your settings
```

### Run

```bash
# Interactive mode
actgpt run

# Single instruction
actgpt execute "Go to google.com and search for 'AI news'"
```

---

## 💻 CLI Usage

ActGPT provides a feature-rich command-line interface:

### Interactive Mode

```bash
# Start with defaults
actgpt run

# Customize model and browser
actgpt run --model gpt-4o --browser chrome --headless

# Use a specific config file
actgpt run --config my-config.yaml --safety strict
```

### Single Instruction

```bash
# Execute one instruction and exit
actgpt execute "Go to wikipedia.org and search for 'Python programming'"

# Headless execution
actgpt execute "Go to example.com and take a screenshot" --headless
```

### History & Configuration

```bash
# View recent actions
actgpt history --limit 10

# Show current configuration
actgpt config --show

# Validate configuration
actgpt config --validate

# Create template config
actgpt config --init

# Print version info
actgpt version
```

---

## 🐍 Python API

Use ActGPT as a library in your own Python projects:

```python
from actgpt import ActGPTAgent, Settings

# Configure
settings = Settings(
    openai_api_key="sk-your-key-here",
    model="gpt-4o-mini",
    browser="chrome",
    headless=True,
    safety_level="moderate",
)

# Create agent and execute
agent = ActGPTAgent(settings)
try:
    result = agent.execute("Go to google.com and search for 'AI news'")
    print(result)
finally:
    agent.close()
```

### Context Manager

```python
from actgpt import ActGPTAgent, Settings

settings = Settings(openai_api_key="sk-...")

with ActGPTAgent(settings) as agent:
    agent.execute("Go to github.com")
    agent.execute("Search for 'actgpt'")
    agent.execute("Click on the first result")
```

### Multi-Step Workflow

```python
from actgpt import ActGPTAgent, Settings

settings = Settings(
    openai_api_key="sk-...",
    headless=True,
    cost_limit_usd=5.0,
)

agent = ActGPTAgent(settings)
try:
    # The agent maintains context between instructions
    agent.execute("Go to wikipedia.org")
    agent.execute("Search for 'ChatGPT'")
    agent.execute("Find paragraphs with text longer than 50 characters and print them")
finally:
    agent.close()
```

---

## ⚙️ Configuration Reference

ActGPT supports multiple configuration sources with the following priority:

1. **CLI arguments** (`--model`, `--browser`, `--headless`, `--safety`)
2. **Environment variables** (`ACTGPT_MODEL`, `ACTGPT_BROWSER`, etc.)
3. **`.env` file**
4. **YAML config file** (`conf/config.yaml`)
5. **Built-in defaults**

### YAML Configuration

```yaml
# conf/config.yaml

# API Settings
openai_api_key: "sk-your-key-here"
model: "gpt-4o-mini"           # gpt-4o | gpt-4o-mini | gpt-4-turbo | gpt-4 | gpt-3.5-turbo
temperature: 0.0
max_tokens: 2048

# Browser Settings
browser: "chrome"              # chrome | firefox | edge
headless: false
user_data_dir: "user_data"
page_load_timeout: 30
window_width: 1920
window_height: 1080

# Safety
safety_level: "moderate"       # strict | moderate | permissive
max_actions_per_session: 100
blocked_domains: []
enable_screenshots: true

# Cost Control
cost_limit_usd: 10.0

# Logging
log_level: "INFO"
```

### Environment Variables

All settings use the `ACTGPT_` prefix:

| Variable | Description | Default |
|----------|-------------|---------|
| `ACTGPT_OPENAI_API_KEY` | OpenAI API key | *required* |
| `ACTGPT_MODEL` | AI model | `gpt-4o-mini` |
| `ACTGPT_BROWSER` | Browser backend | `chrome` |
| `ACTGPT_HEADLESS` | Headless mode | `false` |
| `ACTGPT_SAFETY_LEVEL` | Safety level | `moderate` |
| `ACTGPT_COST_LIMIT_USD` | Max cost per session | `10.0` |
| `ACTGPT_LOG_LEVEL` | Logging level | `INFO` |

---

## 🔌 Plugin System

Extend ActGPT with custom plugins:

```python
from actgpt.plugins.base import Plugin, action

class ScreenshotPlugin(Plugin):
    """Capture screenshots on demand via plugin action."""

    @property
    def name(self) -> str:
        return "screenshots"

    @property
    def description(self) -> str:
        return "Capture and save browser screenshots."

    @action(
        name="save_screenshot",
        description="Save a screenshot of the current page.",
        example='save_screenshot(env, "output.png")',
    )
    def save_screenshot(self, env, filepath: str = "screenshot.png") -> None:
        env.take_screenshot(filepath=filepath)
```

Register it in your agent:

```python
from actgpt import ActGPTAgent, Settings

agent = ActGPTAgent(Settings(openai_api_key="sk-..."))
agent.plugins.register(ScreenshotPlugin())
```

### Built-in Plugins

| Plugin | Actions | Description |
|--------|---------|-------------|
| **NavigationPlugin** | `goto`, `go_back`, `go_forward`, `refresh_page`, `scroll_down`, `scroll_up`, `get_page_info` | Page navigation and scrolling |
| **FormsPlugin** | `find_textbox`, `fill_field`, `submit_form`, `select_option`, `check_checkbox` | Form interaction |
| **SearchPlugin** | `google_search`, `wikipedia_search`, `extract_search_results` | Search engine automation |

---

## 🛡️ Safety & Security

ActGPT takes security seriously with a multi-layered approach:

### Safety Levels

| Level | Description | Use Case |
|-------|-------------|----------|
| **Strict** | Only whitelisted operations. Blocks file I/O, subprocess, network calls outside Selenium. | Untrusted environments, demos |
| **Moderate** | Blocks dangerous patterns while allowing common libraries (`json`, `re`, `time`). | Default — daily use |
| **Permissive** | Blocklist-based — only blocks the most dangerous operations. | Trusted, isolated environments |

### Security Features

- **AST-based code validation** — Generated code is parsed and analyzed before execution.
- **Sandboxed execution** — Code runs in a restricted namespace with limited builtins.
- **Domain blocking** — Prevent navigation to sensitive domains.
- **Action limits** — Configurable maximum actions per session.
- **Cost limits** — Automatic shutdown when API costs reach the configured threshold.
- **Audit logging** — Every instruction, generated code, and result is logged.

---

## 🐳 Docker

Run ActGPT in a container with Chrome pre-installed:

### Build

```bash
docker build -t actgpt .
```

### Run

```bash
# Interactive mode (headless by default in Docker)
docker run -it -e ACTGPT_OPENAI_API_KEY=sk-... actgpt

# Single instruction
docker run -e ACTGPT_OPENAI_API_KEY=sk-... actgpt execute "Go to example.com"

# With custom config
docker run -it \
  -e ACTGPT_OPENAI_API_KEY=sk-... \
  -e ACTGPT_MODEL=gpt-4o \
  -e ACTGPT_COST_LIMIT_USD=5.0 \
  actgpt
```

### Docker Compose

```yaml
version: "3.8"
services:
  actgpt:
    build: .
    environment:
      - ACTGPT_OPENAI_API_KEY=${ACTGPT_OPENAI_API_KEY}
      - ACTGPT_HEADLESS=true
      - ACTGPT_MODEL=gpt-4o-mini
    stdin_open: true
    tty: true
```

---

## 🧪 Development

### Setup

```bash
git clone https://github.com/sankeerthrao/ActGPT.git
cd ActGPT
pip install -e ".[dev]"
pre-commit install
```

### Testing

```bash
# Run unit tests
pytest tests/ -m unit -v

# Run with coverage
pytest tests/ -v --cov=actgpt --cov-report=html

# Run all tests (requires browser)
pytest tests/ -v
```

### Linting

```bash
# Check
ruff check actgpt/ tests/
ruff format --check actgpt/ tests/

# Fix
ruff check --fix actgpt/ tests/
ruff format actgpt/ tests/
```

### Type Checking

```bash
mypy actgpt/
```

---

## 🤝 Contributing

Contributions are welcome! Here's how to get started:

1. **Fork** the repository
2. **Create** a feature branch: `git checkout -b feature/amazing-feature`
3. **Make** your changes with tests
4. **Lint** and test: `ruff check . && pytest tests/ -m unit`
5. **Commit**: `git commit -m "feat: add amazing feature"`
6. **Push**: `git push origin feature/amazing-feature`
7. **Open** a Pull Request

### Guidelines

- Follow the existing code style (enforced by `ruff`)
- Add tests for new features
- Update documentation for user-facing changes
- Keep PRs focused and small
- Use [Conventional Commits](https://www.conventionalcommits.org/)

---

## 📁 Project Structure

```
ActGPT/
├── actgpt/
│   ├── __init__.py          # Package root, exports ActGPTAgent & Settings
│   ├── core/                # Agent, browser, LLM, config
│   │   ├── agent.py         # Main ActGPTAgent orchestrator
│   │   ├── browser.py       # Selenium browser environment
│   │   ├── config.py        # Pydantic settings management
│   │   └── llm.py           # OpenAI API wrapper with cost tracking
│   ├── cli/                 # Command-line interface (click + rich)
│   │   └── main.py          # CLI commands: run, execute, history, config
│   ├── plugins/             # Plugin system
│   ├── safety/              # Code validation & sandbox
│   └── utils/               # Shared utilities
├── conf/
│   └── config.yaml          # Default configuration file
├── tests/                   # Test suite
├── docs/
│   └── ARCHITECTURE.md      # Architecture documentation
├── Dockerfile               # Docker image with Chrome
├── pyproject.toml           # Package configuration
└── .github/workflows/       # CI/CD pipelines
```

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

<p align="center">
  Built with ❤️ by the ActGPT community
</p>
