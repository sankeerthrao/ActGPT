"""Tests for actgpt.plugins — plugin base, registry, and built-in plugins."""

from __future__ import annotations

import pytest

from actgpt.plugins.base import Plugin, PluginRegistry, action

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


class DummyPlugin(Plugin):
    """A minimal plugin for testing."""

    @property
    def name(self) -> str:
        return "dummy"

    @property
    def description(self) -> str:
        return "A dummy plugin for tests."

    @action(name="do_thing", description="Does a thing.", example="do_thing()")
    def do_thing(self) -> str:
        return "did thing"

    @action(name="do_other", description="Does another thing.", example="do_other(x)")
    def do_other(self, x: int) -> int:
        return x * 2


class AnotherPlugin(Plugin):
    @property
    def name(self) -> str:
        return "another"

    @property
    def description(self) -> str:
        return "Another plugin."


# ---------------------------------------------------------------------------
# @action decorator
# ---------------------------------------------------------------------------


class TestActionDecorator:
    def test_marks_method_with_metadata(self):
        plugin = DummyPlugin()
        meta = getattr(plugin.do_thing, "_plugin_action_meta", None)
        assert meta is not None
        assert meta["name"] == "do_thing"
        assert meta["description"] == "Does a thing."

    def test_decorated_method_still_callable(self):
        plugin = DummyPlugin()
        assert plugin.do_thing() == "did thing"
        assert plugin.do_other(5) == 10


# ---------------------------------------------------------------------------
# Plugin.get_actions()
# ---------------------------------------------------------------------------


class TestPluginGetActions:
    def test_returns_all_decorated_actions(self):
        plugin = DummyPlugin()
        actions = plugin.get_actions()
        names = {a["name"] for a in actions}
        assert "do_thing" in names
        assert "do_other" in names

    def test_action_has_expected_keys(self):
        plugin = DummyPlugin()
        actions = plugin.get_actions()
        for act in actions:
            assert "name" in act
            assert "description" in act
            assert "example" in act
            assert "method" in act
            assert "plugin" in act
            assert "parameters" in act

    def test_action_plugin_name_is_set(self):
        plugin = DummyPlugin()
        actions = plugin.get_actions()
        assert all(a["plugin"] == "dummy" for a in actions)

    def test_parameters_discovered(self):
        plugin = DummyPlugin()
        actions = plugin.get_actions()
        other_action = next(a for a in actions if a["name"] == "do_other")
        assert "x" in other_action["parameters"]

    def test_plugin_with_no_actions(self):
        plugin = AnotherPlugin()
        assert plugin.get_actions() == []


# ---------------------------------------------------------------------------
# PluginRegistry
# ---------------------------------------------------------------------------


class TestPluginRegistry:
    def test_register_and_list(self):
        registry = PluginRegistry()
        registry.register(DummyPlugin())
        assert "dummy" in registry.list_plugins()

    def test_register_duplicate_raises(self):
        registry = PluginRegistry()
        registry.register(DummyPlugin())
        with pytest.raises(ValueError, match="already registered"):
            registry.register(DummyPlugin())

    def test_get_plugin(self):
        registry = PluginRegistry()
        registry.register(DummyPlugin())
        plugin = registry.get_plugin("dummy")
        assert plugin.name == "dummy"

    def test_get_plugin_missing_raises(self):
        registry = PluginRegistry()
        with pytest.raises(KeyError, match="not registered"):
            registry.get_plugin("nonexistent")

    def test_get_all_actions(self):
        registry = PluginRegistry()
        registry.register(DummyPlugin())
        registry.register(AnotherPlugin())
        actions = registry.get_all_actions()
        # DummyPlugin has 2 actions, AnotherPlugin has 0
        assert len(actions) == 2

    def test_get_prompt_context(self):
        registry = PluginRegistry()
        registry.register(DummyPlugin())
        context = registry.get_prompt_context()
        assert "dummy" in context
        assert "do_thing" in context
        assert "do_other" in context

    def test_reset(self):
        registry = PluginRegistry()
        registry.register(DummyPlugin())
        assert len(registry.list_plugins()) == 1
        registry.reset()
        assert len(registry.list_plugins()) == 0

    def test_singleton_behavior(self):
        r1 = PluginRegistry()
        r2 = PluginRegistry()
        assert r1 is r2

    def test_register_multiple_plugins(self):
        registry = PluginRegistry()
        registry.register(DummyPlugin())
        registry.register(AnotherPlugin())
        assert set(registry.list_plugins()) == {"dummy", "another"}
