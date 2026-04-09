"""Base plugin framework — decorators, abstract base class, and registry.

Provides the ``@action`` decorator for marking plugin methods, the ``Plugin``
abstract base class that all plugins inherit from, and the ``PluginRegistry``
singleton that aggregates plugins and their actions.
"""

from __future__ import annotations

import inspect
import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from actgpt.core.browser import BrowserEnv

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# @action decorator
# ---------------------------------------------------------------------------

_ACTION_ATTR = "_plugin_action_meta"


def action(
    name: str,
    description: str,
    example: str = "",
) -> Callable[..., Any]:
    """Decorator that marks a method as a plugin action.

    Args:
        name: Short machine-readable action name (e.g. ``"goto"``).
        description: Human-readable description shown to the LLM.
        example: Optional usage example.
    """

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        setattr(fn, _ACTION_ATTR, {
            "name": name,
            "description": description,
            "example": example,
        })
        return fn

    return decorator


# ---------------------------------------------------------------------------
# Plugin abstract base class
# ---------------------------------------------------------------------------


class Plugin(ABC):
    """Abstract base class for all ActGPT plugins.

    Subclasses must provide ``name`` and ``description`` properties and may
    override ``setup`` to perform one-time initialisation when the browser
    environment becomes available.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for this plugin."""

    @property
    @abstractmethod
    def description(self) -> str:
        """Short human-readable description of the plugin's purpose."""

    def setup(self, env: BrowserEnv) -> None:
        """Optional one-time setup called when the plugin is loaded.

        Override this to perform initialisation that requires the browser
        environment (e.g. injecting scripts, verifying capabilities).
        """

    def get_actions(self) -> list[dict[str, Any]]:
        """Return metadata for every ``@action``-decorated method.

        Each entry is a dict with keys ``name``, ``description``,
        ``example``, ``method``, and ``plugin``.
        """
        actions: list[dict[str, Any]] = []
        for attr_name in dir(self):
            try:
                attr = getattr(self, attr_name)
            except Exception:  # noqa: BLE001
                continue
            meta = getattr(attr, _ACTION_ATTR, None)
            if meta is not None:
                sig = inspect.signature(attr)
                params = [
                    p.name
                    for p in sig.parameters.values()
                    if p.name not in ("self",)
                ]
                actions.append({
                    "name": meta["name"],
                    "description": meta["description"],
                    "example": meta["example"],
                    "method": attr,
                    "plugin": self.name,
                    "parameters": params,
                })
        return actions


# ---------------------------------------------------------------------------
# PluginRegistry (singleton)
# ---------------------------------------------------------------------------


class PluginRegistry:
    """Central registry that holds all loaded plugins (singleton)."""

    _instance: PluginRegistry | None = None
    _plugins: dict[str, Plugin]

    def __new__(cls) -> PluginRegistry:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._plugins = {}
        return cls._instance

    # -- public API ---------------------------------------------------------

    def reset(self) -> None:
        """Remove all registered plugins. Useful for testing."""
        self._plugins.clear()

    def register(self, plugin: Plugin) -> None:
        """Register a plugin instance.

        Raises:
            ValueError: If a plugin with the same name is already registered.
        """
        if plugin.name in self._plugins:
            raise ValueError(
                f"Plugin '{plugin.name}' is already registered."
            )
        self._plugins[plugin.name] = plugin
        logger.info("Registered plugin: %s", plugin.name)

    def get_plugin(self, name: str) -> Plugin:
        """Retrieve a registered plugin by name.

        Raises:
            KeyError: If no plugin with that name exists.
        """
        try:
            return self._plugins[name]
        except KeyError:
            raise KeyError(f"Plugin '{name}' is not registered.") from None

    def list_plugins(self) -> list[str]:
        """Return the names of all registered plugins."""
        return list(self._plugins.keys())

    def get_all_actions(self) -> list[dict[str, Any]]:
        """Aggregate actions from every registered plugin."""
        actions: list[dict[str, Any]] = []
        for plugin in self._plugins.values():
            actions.extend(plugin.get_actions())
        return actions

    def get_prompt_context(self) -> str:
        """Generate a prompt fragment describing all available actions.

        This text is intended to be injected into the LLM system prompt so
        the model knows which actions it can invoke.
        """
        lines: list[str] = ["Available plugin actions:"]
        for plugin in self._plugins.values():
            lines.append(f"\n## {plugin.name} — {plugin.description}")
            for act in plugin.get_actions():
                params_str = ", ".join(act["parameters"])
                line = f"  - {act['name']}({params_str}): {act['description']}"
                if act["example"]:
                    line += f"  Example: {act['example']}"
                lines.append(line)
        return "\n".join(lines)
