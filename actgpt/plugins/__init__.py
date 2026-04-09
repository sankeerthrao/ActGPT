"""Plugin system — extensible actions for browser automation.

Plugins register actions that the AI agent can use. Built-in plugins
cover common tasks; users can create custom plugins.
"""
from actgpt.plugins.base import Plugin, PluginRegistry, action
from actgpt.plugins.navigation import NavigationPlugin
from actgpt.plugins.forms import FormsPlugin
from actgpt.plugins.search import SearchPlugin

__all__ = ["Plugin", "PluginRegistry", "action", "NavigationPlugin", "FormsPlugin", "SearchPlugin"]
