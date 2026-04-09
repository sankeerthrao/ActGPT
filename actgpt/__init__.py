"""ActGPT - AI-powered browser automation agent.

Tell it what to do, and it does it. Search Google, post tweets, fill forms,
navigate the web — all through natural language instructions.

Usage:
    from actgpt import ActGPTAgent, Settings

    settings = Settings(openai_api_key="sk-...")
    agent = ActGPTAgent(settings)
    agent.execute("Go to google.com and search for 'AI news'")
"""

__version__ = "2.0.0"


def __getattr__(name: str):  # type: ignore[override]
    """Lazy imports to avoid loading selenium/openai/PIL on bare `import actgpt`."""
    _lazy = {
        "ActGPTAgent": "actgpt.core.agent",
        "Settings": "actgpt.core.config",
        "BrowserEnv": "actgpt.core.browser",
    }
    if name in _lazy:
        import importlib

        module = importlib.import_module(_lazy[name])
        return getattr(module, name)
    raise AttributeError(f"module 'actgpt' has no attribute {name!r}")


__all__ = ["ActGPTAgent", "Settings", "BrowserEnv", "__version__"]
